"""
Human approval workflow, sitting on top of the RAG loop, not inside it.

ask() (in rag.py) produces a draft answer: retrieval, generation,
citations, confidence check, but it has no concept of "published" or
"pending". That's deliberate. Submitting a draft for review, and
approving or rejecting it, is a distinct concern from generating the
draft in the first place, so it lives in its own module rather than
being folded into ask().

This mirrors TOPdesk's own stated principle: AI proposes, a person
decides. Nothing here is shown to an end user until a human, an IT
agent using this tool, not the original requester, has reviewed it.

Governance note on what happens after approval: an approved answer gets
published back into the knowledge base as a new, searchable chunk, so
future similar questions can be answered directly from it. This is
deliberately NOT indistinguishable from the original resolved-ticket
chunks. It's tagged source="ai_generated_approved" in both the vector
store metadata and the metadata store, versus source="resolved_ticket"
for the original data. Two reasons this distinction matters, not just
as a nice-to-have:
1. Without it, the knowledge base can quietly fill with near-duplicate,
   AI-paraphrased content over time, adding noise that can hurt
   retrieval quality rather than help it.
2. Without it, AI-generated content silently becomes a source that
   future AI generations retrieve from and build on, a feedback loop
   that's easy to miss precisely because every individual step still
   passed human review. Being able to query "show me everything in the
   knowledge base that originated from an AI answer, not an original
   ticket" is what makes that loop auditable instead of invisible.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import sqlite3

from app import metadata_store, vector_store
from app.embeddings import embed_text


def init_db() -> None:
    with sqlite3.connect(metadata_store.DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS reviews (
                review_id INTEGER PRIMARY KEY AUTOINCREMENT,
                question TEXT NOT NULL,
                answer TEXT NOT NULL,
                cited_chunk_ids TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                reviewer TEXT,
                reviewer_notes TEXT,
                published_chunk_id TEXT,
                created_at TEXT NOT NULL,
                reviewed_at TEXT
            )
            """
        )


def submit_for_review(question: str, result: dict) -> int:
    """Submit a draft answer (the output of rag.ask()) for human review.

    Only called for results that actually contain an answer, there's
    nothing to review for a result where generation was skipped or
    declined, that's already a final, humanless "I don't know".

    Returns the new review_id.
    """
    cited_ids = [chunk["id"] for chunk in result["citations"]]
    created_at = datetime.now(timezone.utc).isoformat()

    with sqlite3.connect(metadata_store.DB_PATH) as conn:
        cursor = conn.execute(
            """
            INSERT INTO reviews (question, answer, cited_chunk_ids, status, created_at)
            VALUES (?, ?, ?, 'pending', ?)
            """,
            (question, result["answer"], json.dumps(cited_ids), created_at),
        )
        return cursor.lastrowid


def list_pending() -> list[dict]:
    """List all reviews still awaiting a decision."""
    with sqlite3.connect(metadata_store.DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT * FROM reviews WHERE status = 'pending' ORDER BY created_at"
        ).fetchall()
    return [dict(row) for row in rows]


def get_review(review_id: int) -> dict | None:
    with sqlite3.connect(metadata_store.DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT * FROM reviews WHERE review_id = ?", (review_id,)
        ).fetchone()
    return dict(row) if row else None


def _publish_to_knowledge_base(review_id: int, question: str, answer: str) -> str:
    """Turn an approved answer into a new, searchable knowledge chunk.

    Tagged source="ai_generated_approved" throughout, see the module
    docstring for why that tag matters.
    """
    chunk_id = f"review-{review_id}"
    passage = f"Question: {question}\nAnswer: {answer}"
    embedding = embed_text(passage)

    vector_store.add_chunk(
        chunk_id=chunk_id,
        text=passage,
        embedding=embedding,
        metadata={
            "source": "ai_generated_approved",
            "review_id": review_id,
        },
    )
    metadata_store.record_chunk(
        chunk_id=chunk_id,
        text=passage,
        source_ticket_id=None,
        source="ai_generated_approved",
    )
    return chunk_id


def approve(review_id: int, reviewer: str | None = None) -> dict | None:
    """Approve a pending answer: mark it approved, then publish it back
    into the knowledge base as a new, distinctly tagged chunk.

    Returns the updated review (including the new published_chunk_id),
    or None if review_id doesn't exist.
    """
    review = get_review(review_id)
    if review is None:
        return None

    chunk_id = _publish_to_knowledge_base(review_id, review["question"], review["answer"])

    reviewed_at = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(metadata_store.DB_PATH) as conn:
        conn.execute(
            """
            UPDATE reviews
            SET status = 'approved', reviewer = ?, reviewed_at = ?, published_chunk_id = ?
            WHERE review_id = ?
            """,
            (reviewer, reviewed_at, chunk_id, review_id),
        )
    return get_review(review_id)


def reject(review_id: int, reviewer: str | None = None, reason: str | None = None) -> dict | None:
    """Reject a pending answer. Nothing gets published. Returns the
    updated review, or None if review_id doesn't exist."""
    reviewed_at = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(metadata_store.DB_PATH) as conn:
        conn.execute(
            """
            UPDATE reviews
            SET status = 'rejected', reviewer = ?, reviewer_notes = ?, reviewed_at = ?
            WHERE review_id = ?
            """,
            (reviewer, reason, reviewed_at, review_id),
        )
    return get_review(review_id)
