"""Tests for app/citations.py"""
from __future__ import annotations

from app.citations import resolve_citations

RETRIEVED = [
    {"id": "ticket-1", "text": "VPN issue resolved.", "metadata": {}},
    {"id": "ticket-2", "text": "Access issue resolved.", "metadata": {}},
]


def test_valid_citation_resolves():
    result = resolve_citations(["ticket-1"], RETRIEVED)

    assert len(result["valid"]) == 1
    assert result["valid"][0]["id"] == "ticket-1"
    assert result["invalid"] == []
    assert result["has_unverified_citations"] is False


def test_hallucinated_citation_is_flagged():
    result = resolve_citations(["ticket-1", "ticket-999"], RETRIEVED)

    assert [c["id"] for c in result["valid"]] == ["ticket-1"]
    assert result["invalid"] == ["ticket-999"]
    assert result["has_unverified_citations"] is True


def test_empty_citations():
    result = resolve_citations([], RETRIEVED)

    assert result["valid"] == []
    assert result["invalid"] == []
    assert result["has_unverified_citations"] is False


def test_all_citations_invalid():
    result = resolve_citations(["ticket-999"], RETRIEVED)

    assert result["valid"] == []
    assert result["invalid"] == ["ticket-999"]
    assert result["has_unverified_citations"] is True
