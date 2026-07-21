"""
Retrieval-level confidence check: decide whether the best retrieved
chunk is even worth generating an answer from, before spending an API
call finding out.

This is deliberately separate from generation-level confidence
(Claude's own sufficient_context self-report in generation.py). The two
catch different failure modes:
- This check catches "nothing in the knowledge base is even topically
  close to this question", cheap, fast, no API call needed.
- Claude's self-report catches the subtler case where retrieved chunks
  are topically similar (so they'd pass this check) but don't actually
  contain the specific answer, something only reading the full text can
  catch, not a similarity score alone.

IMPORTANT, read before trusting this threshold: MAX_DISTANCE is a
placeholder, not a tuned value. It was chosen without real embeddings or
real evaluation data, since this build environment can't download the
actual embedding model (see docs/build-log.md). Once this runs on a
machine with the real model and a real set of test questions, this
threshold should be re-tuned empirically, for example by checking what
distance scores show up for genuinely relevant vs. genuinely irrelevant
matches on your actual data, rather than trusted as-is.
"""
from __future__ import annotations

# Chroma returns squared L2 distance here since our embeddings are
# normalized to unit length; lower distance means a closer match.
# Placeholder starting point, see module docstring above.
MAX_DISTANCE = 1.0


def is_confident(chunks: list[dict]) -> bool:
    """Return False if there's nothing worth generating an answer from:
    either no chunks were retrieved at all, or the single best match is
    farther than MAX_DISTANCE, meaning even our closest result isn't a
    good match."""
    if not chunks:
        return False
    best_distance = chunks[0]["distance"]
    return best_distance <= MAX_DISTANCE
