"""
Tests for app/rag.py, the orchestration layer. Retrieval and generation
are mocked at the points ask() actually uses them, following the
patch-target lesson from the confidence-handling branch: patch where a
name is used (app.rag.X), not where it's defined (app.retrieval.X etc.),
since `from X import Y` copies the reference at import time.
"""
from __future__ import annotations

from unittest.mock import patch

from app.rag import ask

SAMPLE_CHUNKS = [{"id": "ticket-1", "text": "VPN issue resolved.", "metadata": {}, "distance": 0.1}]


def test_ask_confident_path_calls_generation():
    fake_generation = {
        "answer": "Clear the cached credentials.",
        "cited_chunk_ids": ["ticket-1"],
        "sufficient_context": True,
    }
    with patch("app.rag.retrieve", return_value=SAMPLE_CHUNKS), \
         patch("app.rag.is_confident", return_value=True), \
         patch("app.rag.generate_answer", return_value=fake_generation) as mock_gen:
        result = ask("How do I fix VPN?")

    assert mock_gen.called
    assert result["answer"] == "Clear the cached credentials."
    assert "skipped_generation" not in result
    assert [c["id"] for c in result["citations"]] == ["ticket-1"]
    assert result["has_unverified_citations"] is False


def test_ask_low_confidence_skips_generation():
    with patch("app.rag.retrieve", return_value=SAMPLE_CHUNKS), \
         patch("app.rag.is_confident", return_value=False), \
         patch("app.rag.generate_answer") as mock_gen:
        result = ask("What is the capital of France?")

    assert not mock_gen.called
    assert result["skipped_generation"] is True
    assert result["answer"] is None
    assert "reason" in result


def test_ask_flags_hallucinated_citation():
    fake_generation = {
        "answer": "Clear the cached credentials.",
        "cited_chunk_ids": ["ticket-1", "ticket-999"],
        "sufficient_context": True,
    }
    with patch("app.rag.retrieve", return_value=SAMPLE_CHUNKS), \
         patch("app.rag.is_confident", return_value=True), \
         patch("app.rag.generate_answer", return_value=fake_generation):
        result = ask("some question")

    assert result["has_unverified_citations"] is True
    assert result["unverified_citation_ids"] == ["ticket-999"]
    assert [c["id"] for c in result["citations"]] == ["ticket-1"]
