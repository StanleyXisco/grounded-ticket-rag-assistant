"""
Wraps a local, open source embedding model.

Model choice: all-MiniLM-L6-v2 (via sentence-transformers).

Why this model specifically:
- It's small (about 80MB) and fast enough to run on a CPU, no GPU needed,
  which matters for a project meant to be clonable and runnable by anyone.
- It produces 384-dimensional vectors, a reasonable balance between
  retrieval quality and storage/compute cost for a project this size.
- It's one of the most widely used sentence-embedding models, well
  documented, well understood, and a safe default rather than an exotic
  choice that would need extra justification.

The tradeoff, stated honestly: a commercial embedding model (e.g. Voyage
AI, Anthropic's recommended provider) would likely retrieve more
accurately, especially on domain-specific or ambiguous text. This project
prioritizes being runnable with only ANTHROPIC_API_KEY over maximizing
retrieval quality. That's a deliberate tradeoff, not an oversight.
"""
from __future__ import annotations

from functools import lru_cache

from sentence_transformers import SentenceTransformer

MODEL_NAME = "all-MiniLM-L6-v2"


@lru_cache(maxsize=1)
def _model() -> SentenceTransformer:
    # Cached so the (relatively slow) model load only happens once per
    # process, not once per call to embed_text.
    return SentenceTransformer(MODEL_NAME)


def embed_text(text: str) -> list[float]:
    """Turn a single piece of text into an embedding vector."""
    vector = _model().encode(text, normalize_embeddings=True)
    return vector.tolist()


def embed_batch(texts: list[str]) -> list[list[float]]:
    """Embed multiple texts at once. More efficient than calling
    embed_text in a loop, since the model can batch the computation."""
    vectors = _model().encode(texts, normalize_embeddings=True)
    return vectors.tolist()
