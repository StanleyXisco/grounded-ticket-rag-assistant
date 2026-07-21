"""
The core RAG loop: retrieve relevant chunks, then generate a grounded
answer from them. This is the single entry point both the future REST
API and MCP server will call, neither interface will duplicate this
logic, they'll just call ask().
"""
from __future__ import annotations

from app.citations import resolve_citations
from app.confidence import is_confident
from app.generation import generate_answer
from app.retrieval import retrieve


def _no_confident_match_result(chunks: list[dict]) -> dict:
    """Shape a result for the case where retrieval didn't find anything
    worth generating an answer from, without calling Claude at all."""
    return {
        "answer": None,
        "cited_chunk_ids": [],
        "sufficient_context": False,
        "citations": [],
        "has_unverified_citations": False,
        "retrieved_chunks": chunks,
        "skipped_generation": True,
        "reason": "No sufficiently relevant chunks found in the knowledge base.",
    }


def ask(question: str, top_k: int = 3) -> dict:
    """Answer a question using the knowledge base.

    Returns a dict with the answer, resolved and validated citations,
    whether the retrieved context was sufficient, and the raw retrieved
    chunks. If retrieval doesn't find a confident match, generation is
    skipped entirely and an "I don't know" style result is returned
    immediately, no API call spent.
    """
    chunks = retrieve(question, top_k=top_k)

    if not is_confident(chunks):
        return _no_confident_match_result(chunks)

    result = generate_answer(question, chunks)

    citations = resolve_citations(result["cited_chunk_ids"], chunks)
    result["citations"] = citations["valid"]
    result["has_unverified_citations"] = citations["has_unverified_citations"]
    if citations["invalid"]:
        result["unverified_citation_ids"] = citations["invalid"]

    result["retrieved_chunks"] = chunks
    return result
