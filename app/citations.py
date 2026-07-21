"""
Resolves Claude's cited chunk ids into human-readable source text, and
validates that every citation actually corresponds to a chunk we really
retrieved and handed to the model.

Why validation matters: Claude self-reports which chunk ids it used, but
self-reporting isn't verification. If the model cited an id that was
never in the retrieved set (a hallucinated or malformed citation), a
system that just trusted the report would silently present that as a
verified source. This function is what actually makes "grounded" mean
something, rather than just being a claim in the prompt.
"""
from __future__ import annotations


def resolve_citations(cited_chunk_ids: list[str], retrieved_chunks: list[dict]) -> dict:
    """Check cited_chunk_ids against retrieved_chunks (the same list that
    was handed to generate_answer).

    Returns a dict with:
    - "valid": list of full chunk dicts (id, text, metadata) for citations
      that were genuinely part of the retrieved set, human-readable and
      verifiable.
    - "invalid": list of cited ids that do NOT correspond to any
      retrieved chunk, i.e. likely hallucinated or malformed citations.
    - "has_unverified_citations": True if any invalid citations were
      found, a signal that this answer's grounding should not be fully
      trusted even if sufficient_context was reported as true.
    """
    retrieved_by_id = {chunk["id"]: chunk for chunk in retrieved_chunks}

    valid = []
    invalid = []
    for chunk_id in cited_chunk_ids:
        if chunk_id in retrieved_by_id:
            valid.append(retrieved_by_id[chunk_id])
        else:
            invalid.append(chunk_id)

    return {
        "valid": valid,
        "invalid": invalid,
        "has_unverified_citations": len(invalid) > 0,
    }
