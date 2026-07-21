"""
FastAPI REST service for Grounded Ticket RAG Assistant.

The second of two thin interfaces sitting on the exact same core logic
as mcp_server/server.py, same four capabilities (ask, list pending,
approve, reject), reachable over HTTP instead of through an AI
assistant. Neither interface contains any real logic itself, both call
straight into app/rag.py and app/approval.py, so they can never drift
out of sync with each other.

Endpoints:
    POST /ask                          -> ask a question, optionally
                                           submit the answer for review
    GET  /reviews/pending               -> list draft answers awaiting
                                           review
    POST /reviews/{review_id}/approve  -> approve a pending answer
    POST /reviews/{review_id}/reject   -> reject a pending answer
    GET  /healthz                       -> liveness check
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException

from app import approval, metadata_store
from app.models import ApproveRequest, AnswerResponse, QuestionRequest, RejectRequest, ReviewResponse
from app.rag import ask


@asynccontextmanager
async def lifespan(_: FastAPI):
    metadata_store.init_db()
    approval.init_db()
    yield


app = FastAPI(
    title="Grounded Ticket RAG Assistant",
    description="RAG system answering IT support questions from resolved tickets",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/healthz")
def healthz() -> dict:
    return {"status": "ok"}


@app.post("/ask", response_model=AnswerResponse)
def ask_endpoint(request: QuestionRequest) -> AnswerResponse:
    result = ask(request.question)

    if request.submit_for_review and result.get("answer") is not None:
        result["review_id"] = approval.submit_for_review(request.question, result)

    return AnswerResponse(**result)


@app.get("/reviews/pending", response_model=list[ReviewResponse])
def list_pending_reviews() -> list[ReviewResponse]:
    return [ReviewResponse(**row) for row in approval.list_pending()]


@app.post("/reviews/{review_id}/approve", response_model=ReviewResponse)
def approve_review(review_id: int, request: ApproveRequest) -> ReviewResponse:
    review = approval.approve(review_id, reviewer=request.reviewer)
    if review is None:
        raise HTTPException(status_code=404, detail=f"No review found with id {review_id}")
    return ReviewResponse(**review)


@app.post("/reviews/{review_id}/reject", response_model=ReviewResponse)
def reject_review(review_id: int, request: RejectRequest) -> ReviewResponse:
    review = approval.reject(review_id, reviewer=request.reviewer, reason=request.reason)
    if review is None:
        raise HTTPException(status_code=404, detail=f"No review found with id {review_id}")
    return ReviewResponse(**review)
