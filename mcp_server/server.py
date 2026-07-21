"""
MCP server for Grounded Ticket RAG Assistant.

Exposes the RAG loop and the human approval workflow as MCP tools, same
pattern as TicketAI: a small, deliberately scoped set of tools, not every
internal function. The groundedness evaluation harness is NOT exposed
here, on purpose, it's a development-time check against a known labeled
test set, not something that belongs in a live conversation.

Run with:
    python -m mcp_server.server
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcp.server.fastmcp import FastMCP

from app import approval, metadata_store
from app.rag import ask

mcp = FastMCP("grounded-ticket-rag-assistant")


@mcp.tool()
def ask_knowledge_base(question: str, submit_for_review: bool = False) -> dict:
    """Ask a question against the resolved-ticket knowledge base.

    Returns a grounded answer with validated citations, or an honest
    "I don't know" if nothing relevant was found or the retrieved
    content didn't actually cover the question.

    Args:
        question: The question to ask.
        submit_for_review: If true and an answer was actually generated,
            immediately submit it for human review (see
            list_pending_reviews / approve_answer / reject_answer)
            instead of requiring a separate call.
    """
    result = ask(question)

    if submit_for_review and result.get("answer") is not None:
        review_id = approval.submit_for_review(question, result)
        result["review_id"] = review_id

    return result


@mcp.tool()
def list_pending_reviews() -> list[dict]:
    """List all draft answers currently awaiting human review."""
    return approval.list_pending()


@mcp.tool()
def approve_answer(review_id: int, reviewer: str | None = None) -> dict:
    """Approve a pending draft answer.

    Publishes it back into the knowledge base as a new, searchable
    chunk, explicitly tagged as AI-generated and approved, distinct from
    original resolved-ticket data.

    Args:
        review_id: The id of the pending review to approve.
        reviewer: Optional name/identifier of who approved it.
    """
    review = approval.approve(review_id, reviewer=reviewer)
    if review is None:
        return {"error": f"No review found with id {review_id}"}
    return review


@mcp.tool()
def reject_answer(review_id: int, reviewer: str | None = None, reason: str | None = None) -> dict:
    """Reject a pending draft answer. Nothing gets published.

    Args:
        review_id: The id of the pending review to reject.
        reviewer: Optional name/identifier of who rejected it.
        reason: Optional short explanation of why it was rejected.
    """
    review = approval.reject(review_id, reviewer=reviewer, reason=reason)
    if review is None:
        return {"error": f"No review found with id {review_id}"}
    return review


def main() -> None:
    metadata_store.init_db()
    approval.init_db()
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
