"""
Wraps Chroma, our vector database.

What a vector database actually does: stores embedding vectors alongside
their original text and metadata, then given a new query vector, quickly
finds the stored vectors closest to it (a "nearest neighbor search").
"Closest" here is measured by comparing the angle between vectors (cosine
similarity), not their raw distance, which is why embeddings.py normalizes
every vector to unit length, once vectors are normalized, cosine
similarity and a simple dot product become the same calculation, which is
faster to compute.

Why Chroma specifically, over raw FAISS: Chroma supports adding, updating,
and deleting individual entries in its collection cleanly. FAISS's default
index types are more built for "build once, query many times" and are
awkward to update incrementally. Since one of this project's explicit
features is incremental re-indexing (add a new resolved ticket to the
knowledge base without rebuilding everything), Chroma's update support is
the deciding factor.

Chroma is used here in "persistent client" mode, meaning it writes to
disk (a folder, not a single file) rather than living only in memory, so
the knowledge base survives between runs.
"""
from __future__ import annotations

from pathlib import Path

import chromadb

PERSIST_DIR = Path(__file__).resolve().parent.parent / "chroma_db"
COLLECTION_NAME = "knowledge_chunks"


def _client() -> chromadb.ClientAPI:
    return chromadb.PersistentClient(path=str(PERSIST_DIR))


def _collection():
    # get_or_create_collection is idempotent: safe to call every time,
    # it won't wipe existing data if the collection already exists.
    return _client().get_or_create_collection(name=COLLECTION_NAME)


def add_chunk(chunk_id: str, text: str, embedding: list[float], metadata: dict) -> None:
    """Add or update a single chunk in the vector store.

    Chroma's `upsert` (update-or-insert) is what makes incremental
    re-indexing possible: calling this again with the same chunk_id
    replaces the existing entry instead of duplicating it.

    Chroma rejects an empty metadata dict outright (raises ValueError),
    a real constraint discovered while writing tests for this function.
    Since a chunk with genuinely no metadata is a reasonable thing to
    pass in, this substitutes a minimal placeholder rather than letting
    every caller need to know about and work around Chroma's specific
    validation rule themselves.
    """
    if not metadata:
        metadata = {"_no_metadata": True}

    _collection().upsert(
        ids=[chunk_id],
        embeddings=[embedding],
        documents=[text],
        metadatas=[metadata],
    )


def query(query_embedding: list[float], top_k: int = 3) -> list[dict]:
    """Find the top_k chunks closest to the given query embedding.

    Returns a list of dicts, each with the chunk's id, text, metadata, and
    a distance score (lower distance means a closer, more relevant match).
    """
    results = _collection().query(
        query_embeddings=[query_embedding],
        n_results=top_k,
    )

    matches = []
    for i in range(len(results["ids"][0])):
        matches.append({
            "id": results["ids"][0][i],
            "text": results["documents"][0][i],
            "metadata": results["metadatas"][0][i],
            "distance": results["distances"][0][i],
        })
    return matches


def delete_chunk(chunk_id: str) -> None:
    """Remove a chunk from the vector store, e.g. if its source ticket
    is edited or retracted."""
    _collection().delete(ids=[chunk_id])


def count() -> int:
    """How many chunks are currently stored, mainly useful for tests and
    sanity checks."""
    return _collection().count()
