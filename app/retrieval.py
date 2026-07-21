"""
Retrieval: given a question, find the chunks most likely to answer it.

Important detail: the question must be embedded with the exact same
model used during ingestion (all-MiniLM-L6-v2, via embeddings.py).
Vectors from different embedding models live in unrelated vector spaces,
comparing them would be meaningless even though both are "valid"
embeddings on their own.
"""
from __future__ import annotations

from app import vector_store
from app.embeddings import embed_text

TOP_K = 3


def retrieve(question: str, top_k: int = TOP_K) -> list[dict]:
    """Embed the question and return the top_k closest chunks from the
    vector store, each with its text, metadata, and distance score."""
    query_embedding = embed_text(question)
    return vector_store.query(query_embedding, top_k=top_k)
