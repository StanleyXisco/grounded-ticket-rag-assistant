"""
SQLite metadata storage for ingested knowledge chunks.

Why this exists alongside Chroma: Chroma is good at storing vectors and
doing similarity search, but for this project we also want a clean,
queryable record of what's been ingested (which ticket it came from, when)
separate from the vector store internals. Keeping this in plain SQLite,
the same pattern TicketAI used, means we're not tied to Chroma's specific
metadata query capabilities for anything beyond similarity search itself.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import sqlite3

DB_PATH = Path(__file__).resolve().parent.parent / "grounded_ticket_rag.db"


def init_db() -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS chunks (
                chunk_id TEXT PRIMARY KEY,
                source_ticket_id INTEGER,
                source TEXT NOT NULL DEFAULT 'resolved_ticket',
                text TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )


def record_chunk(
    chunk_id: str,
    text: str,
    source_ticket_id: int | None = None,
    source: str = "resolved_ticket",
) -> None:
    """Record (or update) metadata for a chunk.

    `source` distinguishes where this chunk actually came from:
    "resolved_ticket" for chunks ingested from TicketAI's tickets, or
    "ai_generated_approved" for chunks created from a human-approved
    generated answer (see approval.py). Keeping this explicit, rather
    than just inferring it from whether source_ticket_id is set, means
    anyone auditing the knowledge base later can tell the two apart at
    a glance, not just when they know to check for a null id.
    """
    created_at = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO chunks (chunk_id, source_ticket_id, source, text, created_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(chunk_id) DO UPDATE SET
                text = excluded.text,
                created_at = excluded.created_at
            """,
            (chunk_id, source_ticket_id, source, text, created_at),
        )


def get_chunk(chunk_id: str) -> dict | None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT * FROM chunks WHERE chunk_id = ?", (chunk_id,)
        ).fetchone()
    return dict(row) if row else None


def count_chunks() -> int:
    with sqlite3.connect(DB_PATH) as conn:
        return conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]


def delete_chunk(chunk_id: str) -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM chunks WHERE chunk_id = ?", (chunk_id,))
