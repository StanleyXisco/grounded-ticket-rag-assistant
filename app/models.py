"""
Pydantic models for the REST API.

Unlike TicketAI, where ask() always returns the same shape, this project's
ask() result genuinely varies: a declined answer (skipped_generation) has
different populated fields than a full generated answer. Rather than
force both cases into a rigid schema with lots of fields that don't
apply, AnswerResponse makes the answer-specific fields Optional and
reflects the real shape honestly.
"""
from __future__ import annotations

from pydantic import BaseModel


class QuestionRequest(BaseModel):
    question: str
    submit_for_review: bool = False


class AnswerResponse(BaseModel):
    answer: str | None
    citations: list[dict] = []
    sufficient_context: bool | None = None
    has_unverified_citations: bool = False
    unverified_citation_ids: list[str] | None = None
    skipped_generation: bool = False
    reason: str | None = None
    review_id: int | None = None


class ReviewResponse(BaseModel):
    review_id: int
    question: str
    answer: str
    cited_chunk_ids: str
    status: str
    reviewer: str | None = None
    reviewer_notes: str | None = None
    published_chunk_id: str | None = None
    created_at: str
    reviewed_at: str | None = None


class ApproveRequest(BaseModel):
    reviewer: str | None = None


class RejectRequest(BaseModel):
    reviewer: str | None = None
    reason: str | None = None
