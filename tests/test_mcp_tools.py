"""
Tests for the MCP server's tool functions, calling the underlying Python
functions directly (fast, no MCP transport needed), same pattern as
TicketAI's MCP tests.
"""
from __future__ import annotations

import asyncio
from unittest.mock import patch

from tests.conftest import fake_embed

FAKE_GENERATION = {
    "answer": "Clear cached VPN credentials.",
    "cited_chunk_ids": ["ticket-1"],
    "sufficient_context": True,
}
SAMPLE_CHUNKS = [{"id": "ticket-1", "text": "VPN issue resolved.", "metadata": {}, "distance": 0.1}]


def test_tools_are_registered():
    from mcp_server.server import mcp

    tools = asyncio.run(mcp.list_tools())
    tool_names = {t.name for t in tools}
    assert tool_names == {
        "ask_knowledge_base",
        "list_pending_reviews",
        "approve_answer",
        "reject_answer",
    }


def test_ask_knowledge_base_without_review(isolated_storage, sample_ticket):
    from app import ingestion
    from mcp_server.server import ask_knowledge_base

    with patch("app.ingestion.embed_text", side_effect=fake_embed):
        ingestion.ingest_ticket(sample_ticket)

    with patch("app.rag.retrieve", return_value=SAMPLE_CHUNKS), \
         patch("app.rag.is_confident", return_value=True), \
         patch("app.rag.generate_answer", return_value=FAKE_GENERATION):
        result = ask_knowledge_base("How do I fix VPN?")

    assert result["answer"] == "Clear cached VPN credentials."
    assert "review_id" not in result


def test_ask_knowledge_base_with_review_submission(isolated_storage):
    from app import approval
    from mcp_server.server import ask_knowledge_base

    approval.init_db()

    with patch("app.rag.retrieve", return_value=SAMPLE_CHUNKS), \
         patch("app.rag.is_confident", return_value=True), \
         patch("app.rag.generate_answer", return_value=FAKE_GENERATION):
        result = ask_knowledge_base("How do I fix VPN?", submit_for_review=True)

    assert "review_id" in result
    assert approval.get_review(result["review_id"])["status"] == "pending"


def test_full_review_lifecycle_through_tools(isolated_storage):
    from app import approval
    from mcp_server.server import approve_answer, ask_knowledge_base, list_pending_reviews, reject_answer

    approval.init_db()

    with patch("app.rag.retrieve", return_value=SAMPLE_CHUNKS), \
         patch("app.rag.is_confident", return_value=True), \
         patch("app.rag.generate_answer", return_value=FAKE_GENERATION):
        result = ask_knowledge_base("q", submit_for_review=True)

    assert len(list_pending_reviews()) == 1

    with patch("app.approval.embed_text", side_effect=fake_embed):
        approved = approve_answer(result["review_id"], reviewer="stanley")

    assert approved["status"] == "approved"
    assert len(list_pending_reviews()) == 0


def test_approve_nonexistent_review_returns_error(isolated_storage):
    from app import approval
    from mcp_server.server import approve_answer

    approval.init_db()
    result = approve_answer(9999)
    assert "error" in result


def test_reject_answer(isolated_storage):
    from app import approval
    from mcp_server.server import ask_knowledge_base, reject_answer

    approval.init_db()

    with patch("app.rag.retrieve", return_value=SAMPLE_CHUNKS), \
         patch("app.rag.is_confident", return_value=True), \
         patch("app.rag.generate_answer", return_value=FAKE_GENERATION):
        result = ask_knowledge_base("q", submit_for_review=True)

    rejected = reject_answer(result["review_id"], reviewer="stanley", reason="Not good enough.")
    assert rejected["status"] == "rejected"
    assert rejected["reviewer_notes"] == "Not good enough."
