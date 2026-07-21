"""
Incremental re-indexing: update or remove a single ticket's chunk without
touching anything else in the knowledge base.

This mostly already worked as a side effect of two earlier decisions:
Chroma's add_chunk uses upsert (add-or-replace by id), and
metadata_store.record_chunk uses ON CONFLICT DO UPDATE. Calling
ingest_ticket again with the same ticket_id already replaces the
existing chunk rather than duplicating it, that's exactly why Chroma was
chosen over raw FAISS back in the ingestion branch.

What this module adds deliberately, rather than leaving as an untested
side effect: a clear, named, tested entry point for "this ticket
changed" and "this ticket should no longer be searchable", plus the
missing removal path, which nothing before this branch could actually do
end to end (vector_store had delete_chunk, but metadata_store didn't
until now).
"""
from __future__ import annotations

from app import metadata_store, vector_store
from app.ingestion import ingest_ticket


def update_ticket(ticket: dict) -> str:
    """Re-ingest a ticket whose content has changed.

    Because both storage layers upsert by chunk_id, this cleanly
    replaces the old version rather than creating a duplicate. Returns
    the chunk_id, unchanged from the original ingestion.
    """
    return ingest_ticket(ticket)


def remove_ticket(ticket_id: int) -> None:
    """Remove a ticket's chunk from the knowledge base entirely, e.g. if
    it's retracted or found to be incorrect. Removes from both the
    vector store and the metadata store, safe to call even if the chunk
    doesn't exist."""
    chunk_id = f"ticket-{ticket_id}"
    vector_store.delete_chunk(chunk_id)
    metadata_store.delete_chunk(chunk_id)
