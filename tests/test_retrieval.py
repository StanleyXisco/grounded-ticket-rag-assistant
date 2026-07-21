"""Tests for app/retrieval.py"""
from __future__ import annotations

from unittest.mock import patch

from tests.conftest import fake_embed


def test_retrieve_uses_same_embedding_model_as_ingestion(isolated_storage, sample_ticket):
    from app import ingestion, retrieval

    with patch("app.ingestion.embed_text", side_effect=fake_embed):
        ingestion.ingest_ticket(sample_ticket)

    with patch("app.retrieval.embed_text", side_effect=fake_embed):
        results = retrieval.retrieve("How do I fix a VPN issue?", top_k=1)

    assert len(results) == 1
    assert results[0]["id"] == "ticket-1"


def test_retrieve_respects_top_k(isolated_storage, sample_ticket):
    from app import ingestion, retrieval

    tickets = [dict(sample_ticket, ticket_id=i) for i in range(1, 6)]
    with patch("app.ingestion.embed_text", side_effect=fake_embed):
        ingestion.ingest_tickets(tickets)

    with patch("app.retrieval.embed_text", side_effect=fake_embed):
        results = retrieval.retrieve("some question", top_k=3)

    assert len(results) == 3
