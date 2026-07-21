"""
The core RAG loop: retrieve relevant chunks, then generate a grounded
answer from them. This is the single entry point both the future REST
API and MCP server will call, neither interface will duplicate this
logic, they'll just call ask().
"""
from __future__ import annotations

from app.generation import generate_answer
from app.retrieval import retrieve


def ask(question: str, top_k: int = 3) -> dict:
    """Answer a question using the knowledge base.

    Returns a dict with the answer, citations, whether the retrieved
    context was sufficient, and the raw retrieved chunks (useful for
    debugging and for the confidence-handling logic we'll add next).
    """
    chunks = retrieve(question, top_k=top_k)
    result = generate_answer(question, chunks)
    result["retrieved_chunks"] = chunks
    return result
