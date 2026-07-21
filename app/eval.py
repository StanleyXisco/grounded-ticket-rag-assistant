"""
Evaluation harness: runs a labeled set of test questions through the full
ask() pipeline, checks the result against what was expected, and judges
groundedness independently for anything that was actually answered.

This produces the kind of measurable accuracy figure referenced in
docs/build-log.md, an evidence-backed number, not a claim.
"""
from __future__ import annotations

from app.judge import judge_groundedness
from app.rag import ask


def _actual_behavior(result: dict) -> str:
    """Classify a result as 'answer' or 'decline' based on what ask()
    actually returned, regardless of which internal mechanism caused
    the decline (retrieval-level confidence check or Claude's own
    sufficient_context self-report)."""
    if result.get("skipped_generation"):
        return "decline"
    if result.get("answer") is None or result.get("sufficient_context") is False:
        return "decline"
    return "answer"


def evaluate_question(item: dict) -> dict:
    """Run a single test question through the pipeline and score it
    against its expected behavior."""
    result = ask(item["question"])
    actual = _actual_behavior(result)
    behavior_correct = actual == item["expected_behavior"]

    row = {
        "question": item["question"],
        "expected_behavior": item["expected_behavior"],
        "actual_behavior": actual,
        "behavior_correct": behavior_correct,
        "citation_correct": None,
        "grounded": None,
    }

    if actual == "answer":
        cited_ids = [chunk["id"] for chunk in result["citations"]]
        if item.get("expected_chunk_id"):
            row["citation_correct"] = item["expected_chunk_id"] in cited_ids

        if result["citations"]:
            judgment = judge_groundedness(result["answer"], result["citations"])
            row["grounded"] = judgment["grounded"]
            row["judge_reasoning"] = judgment["reasoning"]
        else:
            # Answered but cited nothing valid, cannot be grounded by
            # definition, no source to check against.
            row["grounded"] = False
            row["judge_reasoning"] = "No valid citations to check against."

    return row


def run_evaluation(questions: list[dict]) -> dict:
    """Run the full test question set and produce a summary report."""
    rows = [evaluate_question(item) for item in questions]

    total = len(rows)
    behavior_correct = sum(1 for r in rows if r["behavior_correct"])

    answered_rows = [r for r in rows if r["actual_behavior"] == "answer"]
    grounded_rows = [r for r in answered_rows if r["grounded"] is not None]
    grounded_correct = sum(1 for r in grounded_rows if r["grounded"])

    citation_checked = [r for r in answered_rows if r["citation_correct"] is not None]
    citation_correct = sum(1 for r in citation_checked if r["citation_correct"])

    summary = {
        "total_questions": total,
        "behavior_accuracy": round(behavior_correct / total, 3) if total else 0,
        "groundedness_rate": round(grounded_correct / len(grounded_rows), 3) if grounded_rows else None,
        "citation_accuracy": round(citation_correct / len(citation_checked), 3) if citation_checked else None,
    }

    return {"summary": summary, "rows": rows}
