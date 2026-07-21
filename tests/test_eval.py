"""
Tests for app/eval.py. ask() and judge_groundedness() are mocked so this
tests the harness's own orchestration and aggregation math, not the
underlying pipeline (already covered by test_rag.py and test_judge.py).
"""
from __future__ import annotations

from unittest.mock import patch

from app.eval import run_evaluation

TEST_QUESTIONS = [
    {"question": "VPN issue", "expected_behavior": "answer", "expected_chunk_id": "ticket-1"},
    {"question": "unrelated question", "expected_behavior": "decline", "expected_chunk_id": None},
    {"question": "access issue", "expected_behavior": "answer", "expected_chunk_id": "ticket-2"},
    {"question": "should have declined", "expected_behavior": "decline", "expected_chunk_id": None},
]

FAKE_ASK_RESULTS = [
    {"answer": "Clear cached creds.", "citations": [{"id": "ticket-1", "text": "..."}], "sufficient_context": True},
    {"answer": None, "citations": [], "sufficient_context": False, "skipped_generation": True},
    {"answer": "Unlock via portal.", "citations": [{"id": "ticket-5", "text": "..."}], "sufficient_context": True},
    {"answer": "Answer it should not have given.", "citations": [{"id": "ticket-3", "text": "..."}], "sufficient_context": True},
]

FAKE_JUDGE_RESULTS = [
    {"grounded": True, "reasoning": "Matches source."},
    {"grounded": False, "reasoning": "Cites wrong ticket."},
    {"grounded": True, "reasoning": "Matches, citation questionable."},
]


def test_run_evaluation_aggregates_correctly():
    with patch("app.eval.ask", side_effect=FAKE_ASK_RESULTS), \
         patch("app.eval.judge_groundedness", side_effect=FAKE_JUDGE_RESULTS):
        report = run_evaluation(TEST_QUESTIONS)

    summary = report["summary"]
    assert summary["total_questions"] == 4
    assert summary["behavior_accuracy"] == 0.75
    assert summary["groundedness_rate"] == round(2 / 3, 3)
    assert summary["citation_accuracy"] == 0.5


def test_run_evaluation_row_details():
    with patch("app.eval.ask", side_effect=FAKE_ASK_RESULTS), \
         patch("app.eval.judge_groundedness", side_effect=FAKE_JUDGE_RESULTS):
        report = run_evaluation(TEST_QUESTIONS)

    rows = report["rows"]
    assert rows[0]["behavior_correct"] is True
    assert rows[0]["citation_correct"] is True

    assert rows[1]["actual_behavior"] == "decline"
    assert rows[1]["citation_correct"] is None  # nothing to check, correctly declined

    assert rows[2]["citation_correct"] is False  # cited ticket-5, expected ticket-2

    assert rows[3]["behavior_correct"] is False  # should have declined but answered


def test_run_evaluation_empty_set():
    report = run_evaluation([])
    assert report["summary"]["total_questions"] == 0
    assert report["summary"]["behavior_accuracy"] == 0
    assert report["rows"] == []
