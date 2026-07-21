"""
The core RAG loop: retrieve relevant chunks, then generate a grounded
answer from them. This is the single entry point both the future REST
API and MCP server will call, neither interface will duplicate this
logic, they'll just call ask().
"""
from __future__ import annotations

from app.citations import resolve_citations
from app.generation import generate_answer
from app.retrieval import retrieve


def ask(question: str, top_k: int = 3) -> dict:
    """Answer a question using the knowledge base.

    Returns a dict with the answer, resolved and validated citations,
    whether the retrieved context was sufficient, and the raw retrieved
    chunks (useful for debugging and for the confidence-handling logic
    we'll add next).
    """
    chunks = retrieve(question, top_k=top_k)
    result = generate_answer(question, chunks)

    citations = resolve_citations(result["cited_chunk_ids"], chunks)
    result["citations"] = citations["valid"]
    result["has_unverified_citations"] = citations["has_unverified_citations"]
    if citations["invalid"]:
        result["unverified_citation_ids"] = citations["invalid"]

    result["retrieved_chunks"] = chunks
    return result
