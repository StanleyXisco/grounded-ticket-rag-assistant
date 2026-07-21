"""Tests for app/approval.py"""
from __future__ import annotations

from unittest.mock import patch

from tests.conftest import fake_embed

FAKE_RESULT = {"answer": "Clear cached VPN credentials.", "citations": [{"id": "ticket-1", "text": "..."}]}


def _init(isolated_storage):
    from app import approval

    approval.init_db()
    return approval


def test_submit_for_review_creates_pending(isolated_storage):
    approval = _init(isolated_storage)

    review_id = approval.submit_for_review("How do I fix VPN?", FAKE_RESULT)
    review = approval.get_review(review_id)

    assert review["status"] == "pending"
    assert review["question"] == "How do I fix VPN?"


def test_list_pending_only_shows_undecided(isolated_storage):
    approval = _init(isolated_storage)

    id1 = approval.submit_for_review("q1", FAKE_RESULT)
    approval.submit_for_review("q2", FAKE_RESULT)

    with patch("app.approval.embed_text", side_effect=fake_embed):
        approval.approve(id1)

    pending = approval.list_pending()
    assert len(pending) == 1
    assert pending[0]["question"] == "q2"


def test_approve_publishes_tagged_chunk(isolated_storage):
    from app import metadata_store, vector_store
    approval = _init(isolated_storage)

    review_id = approval.submit_for_review("How do I fix VPN?", FAKE_RESULT)

    with patch("app.approval.embed_text", side_effect=fake_embed):
        approved = approval.approve(review_id, reviewer="stanley")

    assert approved["status"] == "approved"
    assert approved["reviewer"] == "stanley"
    assert approved["published_chunk_id"] == f"review-{review_id}"
    assert vector_store.count() == 1

    published = metadata_store.get_chunk(approved["published_chunk_id"])
    assert published["source"] == "ai_generated_approved"
    assert published["source_ticket_id"] is None


def test_reject_publishes_nothing(isolated_storage):
    from app import vector_store
    approval = _init(isolated_storage)

    review_id = approval.submit_for_review("q", FAKE_RESULT)
    rejected = approval.reject(review_id, reviewer="stanley", reason="Needs a second source.")

    assert rejected["status"] == "rejected"
    assert rejected["reviewer_notes"] == "Needs a second source."
    assert rejected["published_chunk_id"] is None
    assert vector_store.count() == 0


def test_approve_nonexistent_review_returns_none(isolated_storage):
    approval = _init(isolated_storage)
    assert approval.approve(9999) is None
