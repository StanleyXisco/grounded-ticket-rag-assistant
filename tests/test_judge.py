"""Tests for app/judge.py. The Claude API call is mocked throughout."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.judge import JudgeError, judge_groundedness

SAMPLE_CHUNKS = [{"id": "ticket-1", "text": "VPN issue resolved by clearing cache."}]


def _mock_message(text: str):
    return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)])


def test_judge_groundedness_parses_valid_response(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    fake_client = MagicMock()
    fake_client.messages.create.return_value = _mock_message(
        '{"grounded": true, "reasoning": "Matches the source."}'
    )

    with patch("app.judge._client", return_value=fake_client):
        result = judge_groundedness("Clear the cache.", SAMPLE_CHUNKS)

    assert result["grounded"] is True


def test_judge_groundedness_can_flag_ungrounded(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    fake_client = MagicMock()
    fake_client.messages.create.return_value = _mock_message(
        '{"grounded": false, "reasoning": "Introduces a claim not in the source."}'
    )

    with patch("app.judge._client", return_value=fake_client):
        result = judge_groundedness("Some ungrounded claim.", SAMPLE_CHUNKS)

    assert result["grounded"] is False


def test_judge_groundedness_raises_on_invalid_json(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    fake_client = MagicMock()
    fake_client.messages.create.return_value = _mock_message("not json")

    with patch("app.judge._client", return_value=fake_client):
        with pytest.raises(JudgeError):
            judge_groundedness("answer", SAMPLE_CHUNKS)
