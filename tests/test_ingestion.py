"""Tests for app/ingestion.py"""
from __future__ import annotations

from unittest.mock import patch

from tests.conftest import fake_embed


def test_chunk_ticket_formats_all_fields(sample_ticket):
    from app.ingestion import chunk_ticket

    passage = chunk_ticket(sample_ticket)

    assert sample_ticket["subject"] in passage
    assert sample_ticket["description"] in passage
    assert sample_ticket["summary"] in passage
    assert sample_ticket["suggested_response"] in passage


def test_ingest_ticket_stores_in_both_layers(isolated_storage, sample_ticket):
    from app import ingestion, metadata_store, vector_store

    with patch("app.ingestion.embed_text", side_effect=fake_embed):
        chunk_id = ingestion.ingest_ticket(sample_ticket)

    assert chunk_id == "ticket-1"
    assert vector_store.count() == 1
    assert metadata_store.get_chunk(chunk_id) is not None
    assert metadata_store.get_chunk(chunk_id)["source"] == "resolved_ticket"


def test_ingest_tickets_batch(isolated_storage, sample_ticket):
    from app import ingestion, vector_store

    second_ticket = dict(sample_ticket, ticket_id=2, subject="Different issue")

    with patch("app.ingestion.embed_text", side_effect=fake_embed):
        chunk_ids = ingestion.ingest_tickets([sample_ticket, second_ticket])

    assert chunk_ids == ["ticket-1", "ticket-2"]
    assert vector_store.count() == 2
