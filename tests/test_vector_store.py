"""Tests for app/vector_store.py"""
from __future__ import annotations

from tests.conftest import fake_embed


def test_add_and_query(isolated_storage):
    from app import vector_store

    vector_store.add_chunk("t1", "VPN issue resolved", fake_embed("t1"), {"category": "Network"})
    vector_store.add_chunk("t2", "Password reset handled", fake_embed("t2"), {"category": "Access"})

    assert vector_store.count() == 2

    results = vector_store.query(fake_embed("query"), top_k=2)
    assert len(results) == 2
    assert {r["id"] for r in results} == {"t1", "t2"}


def test_upsert_replaces_not_duplicates(isolated_storage):
    from app import vector_store

    vector_store.add_chunk("t1", "original text", fake_embed("t1"), {})
    vector_store.add_chunk("t1", "updated text", fake_embed("t1"), {})

    assert vector_store.count() == 1
    results = vector_store.query(fake_embed("t1"), top_k=1)
    assert results[0]["text"] == "updated text"


def test_delete_chunk(isolated_storage):
    from app import vector_store

    vector_store.add_chunk("t1", "text", fake_embed("t1"), {})
    vector_store.delete_chunk("t1")
    assert vector_store.count() == 0


def test_query_returns_distance_scores(isolated_storage):
    from app import vector_store

    vector_store.add_chunk("t1", "text", fake_embed("t1"), {})
    results = vector_store.query(fake_embed("query"), top_k=1)
    assert "distance" in results[0]
    assert isinstance(results[0]["distance"], float)
