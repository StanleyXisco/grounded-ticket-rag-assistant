"""
Groundedness judge: a separate, narrow Claude call that checks whether a
generated answer is actually supported by the source text it cited.

Deliberately separate from generate_answer, not a second question in the
same call. Asking the same model to grade its own answer in the same
breath it wrote that answer would be checking its own work with no
independent perspective. A distinct call with a narrower, stricter prompt
is what makes this a real check rather than a rubber stamp.

This does NOT check whether the answer is a *good* answer, only whether
its claims are supported by the cited source, that is a narrower and
more checkable question than "is this a good response."
"""
from __future__ import annotations

import json
import os

import anthropic

MODEL = "claude-sonnet-4-6"

JUDGE_SYSTEM_PROMPT = """You are a strict fact-checker. You will be given
an answer and a source passage that was cited as support for it. Your
only job is to determine whether every factual claim in the answer is
actually supported by the source passage, not whether the answer is well
written or plausible sounding.

Paraphrasing is fine, the answer does not need to use the same words as
the source. But it must not introduce claims, specifics, or conclusions
that the source does not actually contain.

Respond with ONLY a JSON object (no markdown fences, no preamble):
- "grounded": true if every claim in the answer is supported by the
  source, false if the answer introduces anything the source doesn't
  actually say.
- "reasoning": one short sentence explaining your judgment."""


class JudgeError(RuntimeError):
    """Raised when the judge's response can't be parsed."""


def _client() -> anthropic.Anthropic:
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY is not set.")
    return anthropic.Anthropic(api_key=api_key)


def judge_groundedness(answer: str, cited_chunks: list[dict]) -> dict:
    """Check whether `answer` is actually supported by `cited_chunks`
    (the resolved citation chunks from citations.py).

    Returns a dict with "grounded" (bool) and "reasoning" (str).
    """
    source_text = "\n\n".join(chunk["text"] for chunk in cited_chunks)
    user_message = f"Answer: {answer}\n\nSource passage(s):\n{source_text}"

    client = _client()
    message = client.messages.create(
        model=MODEL,
        max_tokens=200,
        system=JUDGE_SYSTEM_PROMPT,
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
        raise JudgeError(f"Could not parse judge response as JSON: {raw_text!r}") from exc

    if "grounded" not in data:
        raise JudgeError(f"Judge response missing 'grounded' key: {data!r}")

    return data
