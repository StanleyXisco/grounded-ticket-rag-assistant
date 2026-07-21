"""Tests for app/main.py, the REST API."""
from __future__ import annotations

from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from tests.conftest import fake_embed

SAMPLE_CHUNKS = [{"id": "ticket-1", "text": "VPN issue resolved.", "metadata": {}, "distance": 0.1}]
FAKE_GENERATION = {
    "answer": "Clear cached VPN credentials.",
    "cited_chunk_ids": ["ticket-1"],
    "sufficient_context": True,
}


@pytest.fixture()
def client(isolated_storage):
    from app.main import app

    with TestClient(app) as test_client:
        yield test_client


def test_healthz(client):
    resp = client.get("/healthz")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_ask_confident_path(client):
    with patch("app.rag.retrieve", return_value=SAMPLE_CHUNKS), \
         patch("app.rag.is_confident", return_value=True), \
         patch("app.rag.generate_answer", return_value=FAKE_GENERATION):
        resp = client.post("/ask", json={"question": "How do I fix VPN?"})

    assert resp.status_code == 200
    body = resp.json()
    assert body["answer"] == "Clear cached VPN credentials."
    assert body["review_id"] is None  # submit_for_review defaults to False


def test_ask_with_review_submission(client):
    with patch("app.rag.retrieve", return_value=SAMPLE_CHUNKS), \
         patch("app.rag.is_confident", return_value=True), \
         patch("app.rag.generate_answer", return_value=FAKE_GENERATION):
        resp = client.post("/ask", json={"question": "q", "submit_for_review": True})

    assert resp.json()["review_id"] is not None


def test_ask_low_confidence_declines(client):
    with patch("app.rag.retrieve", return_value=SAMPLE_CHUNKS), \
         patch("app.rag.is_confident", return_value=False), \
         patch("app.rag.generate_answer") as mock_gen:
        resp = client.post("/ask", json={"question": "unrelated question"})

    assert resp.status_code == 200
    body = resp.json()
    assert body["answer"] is None
    assert body["skipped_generation"] is True
    assert not mock_gen.called


def test_full_review_lifecycle(client):
    with patch("app.rag.retrieve", return_value=SAMPLE_CHUNKS), \
         patch("app.rag.is_confident", return_value=True), \
         patch("app.rag.generate_answer", return_value=FAKE_GENERATION):
        ask_resp = client.post("/ask", json={"question": "q", "submit_for_review": True})
    review_id = ask_resp.json()["review_id"]

    pending = client.get("/reviews/pending")
    assert len(pending.json()) == 1

    with patch("app.approval.embed_text", side_effect=fake_embed):
        approve_resp = client.post(f"/reviews/{review_id}/approve", json={"reviewer": "stanley"})
    assert approve_resp.status_code == 200
    assert approve_resp.json()["status"] == "approved"
    assert approve_resp.json()["published_chunk_id"] is not None

    pending_after = client.get("/reviews/pending")
    assert len(pending_after.json()) == 0


def test_reject_review(client):
    with patch("app.rag.retrieve", return_value=SAMPLE_CHUNKS), \
         patch("app.rag.is_confident", return_value=True), \
         patch("app.rag.generate_answer", return_value=FAKE_GENERATION):
        ask_resp = client.post("/ask", json={"question": "q", "submit_for_review": True})
    review_id = ask_resp.json()["review_id"]

    reject_resp = client.post(f"/reviews/{review_id}/reject", json={"reviewer": "stanley", "reason": "not good"})
    assert reject_resp.status_code == 200
    assert reject_resp.json()["status"] == "rejected"


def test_approve_nonexistent_review_returns_404(client):
    resp = client.post("/reviews/9999/approve", json={})
    assert resp.status_code == 404


def test_reject_nonexistent_review_returns_404(client):
    resp = client.post("/reviews/9999/reject", json={})
    assert resp.status_code == 404
