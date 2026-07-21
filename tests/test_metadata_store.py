"""Tests for app/metadata_store.py"""
from __future__ import annotations


def test_record_and_get_chunk(isolated_storage):
    from app import metadata_store

    metadata_store.record_chunk("t1", "some passage text", source_ticket_id=1, source="resolved_ticket")
    chunk = metadata_store.get_chunk("t1")

    assert chunk["chunk_id"] == "t1"
    assert chunk["source_ticket_id"] == 1
    assert chunk["source"] == "resolved_ticket"


def test_source_defaults_to_resolved_ticket(isolated_storage):
    from app import metadata_store

    metadata_store.record_chunk("t1", "text", source_ticket_id=1)
    assert metadata_store.get_chunk("t1")["source"] == "resolved_ticket"


def test_ai_generated_chunk_has_null_ticket_id(isolated_storage):
    from app import metadata_store

    metadata_store.record_chunk("review-1", "text", source_ticket_id=None, source="ai_generated_approved")
    chunk = metadata_store.get_chunk("review-1")

    assert chunk["source_ticket_id"] is None
    assert chunk["source"] == "ai_generated_approved"


def test_record_chunk_upserts(isolated_storage):
    from app import metadata_store

    metadata_store.record_chunk("t1", "original", source_ticket_id=1)
    metadata_store.record_chunk("t1", "updated", source_ticket_id=1)

    assert metadata_store.count_chunks() == 1
    assert metadata_store.get_chunk("t1")["text"] == "updated"


def test_get_chunk_not_found(isolated_storage):
    from app import metadata_store

    assert metadata_store.get_chunk("does-not-exist") is None


def test_delete_chunk(isolated_storage):
    from app import metadata_store

    metadata_store.record_chunk("t1", "text", source_ticket_id=1)
    metadata_store.delete_chunk("t1")

    assert metadata_store.get_chunk("t1") is None
    assert metadata_store.count_chunks() == 0
