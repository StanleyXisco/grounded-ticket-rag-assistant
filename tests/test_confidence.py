"""Tests for app/confidence.py"""
from __future__ import annotations

from app.confidence import MAX_DISTANCE, is_confident


def test_no_chunks_is_not_confident():
    assert is_confident([]) is False


def test_close_match_is_confident():
    chunks = [{"id": "t1", "distance": 0.1}]
    assert is_confident(chunks) is True


def test_far_match_is_not_confident():
    chunks = [{"id": "t1", "distance": MAX_DISTANCE + 0.5}]
    assert is_confident(chunks) is False


def test_only_best_match_matters():
    # Even if a later chunk is a bad match, the first (best) one is what
    # decides confidence, since query() already returns them sorted.
    chunks = [
        {"id": "t1", "distance": 0.1},
        {"id": "t2", "distance": MAX_DISTANCE + 5},
    ]
    assert is_confident(chunks) is True


def test_boundary_distance_is_confident():
    # Exactly at the threshold should count as confident (<=, not <).
    chunks = [{"id": "t1", "distance": MAX_DISTANCE}]
    assert is_confident(chunks) is True
