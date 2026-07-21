"""Tests for app/generation.py. The Claude API call is mocked throughout."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.generation import GenerationError, generate_answer

VALID_JSON = """{
    "answer": "Clear the cached VPN credentials.",
    "cited_chunk_ids": ["ticket-1"],
    "sufficient_context": true
}"""

SAMPLE_CHUNKS = [{"id": "ticket-1", "text": "VPN issue resolved by clearing cache.", "metadata": {}, "distance": 0.1}]


def _mock_message(text: str):
    return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)])


def test_generate_answer_requires_api_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        generate_answer("question", SAMPLE_CHUNKS)


def test_generate_answer_parses_valid_json(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    fake_client = MagicMock()
    fake_client.messages.create.return_value = _mock_message(VALID_JSON)

    with patch("app.generation._client", return_value=fake_client):
        result = generate_answer("How do I fix VPN?", SAMPLE_CHUNKS)

    assert result["cited_chunk_ids"] == ["ticket-1"]
    assert result["sufficient_context"] is True


def test_generate_answer_strips_markdown_fences(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    fenced = f"```json\n{VALID_JSON}\n```"
    fake_client = MagicMock()
    fake_client.messages.create.return_value = _mock_message(fenced)

    with patch("app.generation._client", return_value=fake_client):
        result = generate_answer("question", SAMPLE_CHUNKS)

    assert result["sufficient_context"] is True


def test_generate_answer_raises_on_invalid_json(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    fake_client = MagicMock()
    fake_client.messages.create.return_value = _mock_message("not json")

    with patch("app.generation._client", return_value=fake_client):
        with pytest.raises(GenerationError, match="Could not parse"):
            generate_answer("question", SAMPLE_CHUNKS)


def test_generate_answer_raises_on_missing_keys(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    incomplete = '{"answer": "something"}'
    fake_client = MagicMock()
    fake_client.messages.create.return_value = _mock_message(incomplete)

    with patch("app.generation._client", return_value=fake_client):
        with pytest.raises(GenerationError, match="missing keys"):
            generate_answer("question", SAMPLE_CHUNKS)
