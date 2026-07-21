"""
Ingestion pipeline: turns a resolved ticket (from TicketAI) into a stored,
searchable knowledge chunk.

As discussed before writing this: a resolved ticket is already close to
one coherent idea, so "chunking" here is less about splitting a long
document and more about formatting, combining the ticket's subject,
description, and resolution into one clean passage that reads naturally
and embeds well, rather than storing four separate ticket fields as
disconnected fragments.
"""
from __future__ import annotations

from app import metadata_store, vector_store
from app.embeddings import embed_text


def chunk_ticket(ticket: dict) -> str:
    """Format a resolved ticket into a single passage suitable for
    embedding and retrieval.

    Expects a dict shaped like TicketAI's saved ticket records: subject,
    description, summary, suggested_response.
    """
    parts = [
        f"Subject: {ticket['subject']}",
        f"Description: {ticket['description']}",
        f"Resolution summary: {ticket['summary']}",
        f"Response given: {ticket['suggested_response']}",
    ]
    return "\n".join(parts)


def ingest_ticket(ticket: dict) -> str:
    """Ingest a single resolved ticket: chunk it, embed it, and store it
    in both the vector store and the metadata store.

    Returns the chunk_id used, so callers can reference it later.
    """
    chunk_id = f"ticket-{ticket['ticket_id']}"
    passage = chunk_ticket(ticket)
    embedding = embed_text(passage)

    vector_store.add_chunk(
        chunk_id=chunk_id,
        text=passage,
        embedding=embedding,
        metadata={
            "source_ticket_id": ticket["ticket_id"],
            "category": ticket.get("category", "Unknown"),
            "source": "resolved_ticket",
        },
    )
    metadata_store.record_chunk(
        chunk_id=chunk_id,
        text=passage,
        source_ticket_id=ticket["ticket_id"],
        source="resolved_ticket",
    )
    return chunk_id


def ingest_tickets(tickets: list[dict]) -> list[str]:
    """Ingest multiple resolved tickets. Returns the list of chunk_ids."""
    return [ingest_ticket(ticket) for ticket in tickets]
