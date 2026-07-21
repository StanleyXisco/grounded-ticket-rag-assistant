"""
Generation: given a question and its retrieved chunks, ask Claude to
produce an answer grounded only in those chunks, with citations.

This is the core of what makes this "RAG" rather than just "search":
the retrieved text isn't shown to the user directly, Claude synthesizes
it into a proper answer, but the system prompt constrains that synthesis
to only use the provided chunks as its source of truth, not its own
general knowledge. This is what "grounding" means here.

We also ask Claude to self-report whether the retrieved context actually
contained enough to answer the question (sufficient_context). This is a
generation-level confidence signal, distinct from the retrieval-level
distance score from vector_store.query, the two are complementary and
the dedicated confidence-handling branch will combine both.
"""
from __future__ import annotations

import json
import os

import anthropic

MODEL = "claude-sonnet-4-6"

SYSTEM_PROMPT = """You are a knowledge base assistant. You will be given a
question and a set of retrieved passages from a knowledge base of resolved
IT support tickets. Each passage has an id.

Answer the question using ONLY information present in the provided
passages. Do not use any outside knowledge, even if you know the answer
from elsewhere. If the passages do not contain enough information to
answer the question, say so honestly rather than guessing.

Respond with ONLY a JSON object (no markdown fences, no preamble) with
exactly these keys:
- "answer": a clear, direct answer to the question, based only on the
  passages. If the passages don't contain enough information, set this
  to null.
- "cited_chunk_ids": a list of the passage ids that support your answer.
  Empty list if you could not answer.
- "sufficient_context": true if the passages contained enough information
  to answer the question, false otherwise."""


class GenerationError(RuntimeError):
    """Raised when Claude's response can't be parsed as valid output."""


def _client() -> anthropic.Anthropic:
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise RuntimeError(
            "ANTHROPIC_API_KEY is not set. Export it or add it to a .env "
            "file before running the service."
        )
    return anthropic.Anthropic(api_key=api_key)


def _format_chunks(chunks: list[dict]) -> str:
    blocks = []
    for chunk in chunks:
        blocks.append(f"[id: {chunk['id']}]\n{chunk['text']}")
    return "\n\n".join(blocks)


def generate_answer(question: str, chunks: list[dict]) -> dict:
    """Generate a grounded, cited answer to `question` using `chunks`
    (the output of retrieval.retrieve).

    Returns a dict matching the JSON contract in SYSTEM_PROMPT. Raises
    GenerationError if Claude's output can't be parsed.
    """
    client = _client()

    user_message = (
        f"Question: {question}\n\n"
        f"Retrieved passages:\n{_format_chunks(chunks)}"
    )

    message = client.messages.create(
        model=MODEL,
        max_tokens=500,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_message}],
    )

    raw_text = "".join(
        block.text for block in message.content if block.type == "text"
    ).strip()

    if raw_text.startswith("```"):
        raw_text = raw_text.strip("`")
        if raw_text.startswith("json"):
            raw_text = raw_text[4:]
        raw_text = raw_text.strip()

    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise GenerationError(f"Could not parse Claude response as JSON: {raw_text!r}") from exc

    required_keys = {"answer", "cited_chunk_ids", "sufficient_context"}
    missing = required_keys - data.keys()
    if missing:
        raise GenerationError(f"Claude response missing keys: {missing}")

    return data
