"""Tests for app/reindexing.py"""
from __future__ import annotations

from unittest.mock import patch

from tests.conftest import fake_embed


def test_update_ticket_replaces_not_duplicates(isolated_storage, sample_ticket):
    from app import metadata_store, reindexing, vector_store

    with patch("app.ingestion.embed_text", side_effect=fake_embed):
        reindexing.update_ticket(sample_ticket)

    original_text = metadata_store.get_chunk("ticket-1")["text"]

    updated = dict(sample_ticket, summary="A different root cause entirely.")
    with patch("app.ingestion.embed_text", side_effect=fake_embed):
        reindexing.update_ticket(updated)

    assert vector_store.count() == 1  # replaced, not duplicated
    new_text = metadata_store.get_chunk("ticket-1")["text"]
    assert new_text != original_text
    assert "A different root cause entirely." in new_text


def test_remove_ticket_clears_both_stores(isolated_storage, sample_ticket):
    from app import metadata_store, reindexing, vector_store

    with patch("app.ingestion.embed_text", side_effect=fake_embed):
        reindexing.update_ticket(sample_ticket)

    reindexing.remove_ticket(1)

    assert vector_store.count() == 0
    assert metadata_store.get_chunk("ticket-1") is None


def test_remove_nonexistent_ticket_does_not_raise(isolated_storage):
    from app import reindexing

    reindexing.remove_ticket(999)  # should not raise
