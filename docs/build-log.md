# Build Log

A record of what was built, in what order, and why. Unlike
`docs/architecture.md` (the design we scoped before writing code), this
log tracks decisions made *during* the build, including ones that changed
from the original plan.

## Setup

Initialized the repo with a README stub, `.gitignore`, and the
architecture document written before any code. Same pattern as TicketAI,
plan first, then build branch by branch.

## feature/ingestion

**What**: `app/embeddings.py`, `app/vector_store.py`,
`app/metadata_store.py`, `app/ingestion.py`.

**Key decisions**:
- Embeddings use a local, open source model (`all-MiniLM-L6-v2` via
  `sentence-transformers`), not a commercial API, so the project only
  ever needs `ANTHROPIC_API_KEY` to run, nothing else. Tradeoff: lower
  retrieval quality than a commercial embedding model like Voyage AI,
  accepted deliberately for reproducibility.
- Vector store is Chroma, not raw FAISS, chosen specifically because
  Chroma supports clean incremental updates (`upsert`), which is what
  makes the later re-indexing feature possible without a full rebuild.
- "Chunking" for this project is closer to formatting than splitting:
  since each resolved ticket is already a short, coherent unit, one
  ticket becomes one chunk (subject, description, resolution combined
  into one passage) rather than being split into smaller pieces.

**Known sandbox limitation**: this build environment blocks network
access to huggingface.co, so the actual embedding model couldn't be
downloaded here. All ingestion logic was verified using placeholder
vectors to confirm the storage and retrieval mechanics work correctly.
The real model will download automatically the first time this runs on
a machine with normal internet access.

## feature/retrieval-generation

**What**: `app/retrieval.py`, `app/generation.py`, `app/rag.py`.

**Key decisions**:
- The question is embedded with the exact same model used at ingestion
  (a common real mistake is comparing vectors from two different
  embedding models, which is meaningless even though both are valid
  embeddings individually).
- `top_k=3` chosen as a starting point for this project. In a
  production system with a larger knowledge base, a two-stage
  retrieve-then-re-rank approach (broad vector search, then a more
  precise cross-encoder re-ranks the shortlist) would be the more
  robust pattern, noted here as a deliberate scope decision, not an
  oversight.
- Grounding is enforced through the system prompt: Claude is instructed
  to answer only from the retrieved passages, and to say so honestly if
  they don't contain enough information, rather than falling back on
  its own general knowledge. Claude also self-reports
  `sufficient_context`, a generation-level signal distinct from the
  retrieval-level distance score.

**Verified**: full loop tested end to end, real retrieval against the
actual vector store, with a mocked Claude response standing in for the
real API call (no key available in this sandbox, same situation as
TicketAI).

## feature/citations

**What**: `app/citations.py`, plus updates to `app/rag.py`.

**Key decision**: Claude self-reports which chunk ids it used, but
self-reporting is not verification. This branch adds an independent
check: every cited id is compared against what was actually retrieved.
Anything cited but not actually present in the retrieved set is flagged
as `unverified`, so the system doesn't silently trust a hallucinated or
malformed citation.

**Verified**: tested both a normal case (valid citation resolves
correctly) and a deliberately broken case (a citation for a chunk that
was never retrieved), confirming the invalid one gets caught and
flagged rather than accepted.

## feature/confidence-handling

**What**: `app/confidence.py`, plus updates to `app/rag.py`.

**Key decision**: this adds a retrieval-level check, separate from and
complementary to the generation-level `sufficient_context` self-report
already in `generation.py`. If the best retrieved chunk's distance score
is too weak, `ask()` skips the generation call entirely and returns an
"I don't know" style result immediately, no API call spent. This catches
"nothing in the knowledge base is even topically close," a cheap, fast
filter. Claude's self-report catches the subtler case of topically
similar chunks that don't actually contain the specific answer, which a
similarity score alone can't detect. Both checks are needed, neither
makes the other redundant.

**Honest limitation**: the distance threshold (`MAX_DISTANCE = 1.0`) is
a placeholder, chosen without real embeddings or real evaluation data,
since this sandbox can't download the actual embedding model. It needs
to be re-tuned empirically once this runs with the real model and a real
set of test questions, documented clearly in the code itself, not just
here.

**Verified**: tested both branches directly, confirmed via a mocked
`is_confident` that generation is called when confident and genuinely
never called at all (not just ignored) when confidence is low. Also hit
and fixed a real `unittest.mock.patch` gotcha along the way, patching
`app.confidence.is_confident` silently did nothing because `rag.py`
imports the name directly (`from app.confidence import is_confident`),
so the patch has to target `app.rag.is_confident`, where the name is
actually used, not where it's defined.

## feature/groundedness-eval

**What**: `app/judge.py`, `app/eval.py`, `data/seed_tickets.json`,
`data/eval_questions.json`.

**Key decisions**:
- Groundedness (does the answer's claims actually trace back to its
  cited source, not just sound plausible) is checked by a genuinely
  separate Claude call with a narrow, strict "fact-checker" prompt, not
  a second question tacked onto the same generation call. Using the
  same model to grade its own answer in the same breath it wrote it
  would be checking its own work with no independent perspective.
- The judge explicitly allows paraphrasing but flags any claim the
  source doesn't actually support, entailment, not exact word matching.
- 8 seed tickets and 12 test questions were drafted together with the
  user before writing code, deliberately split into four categories:
  directly answerable (tests paraphrase handling), topically adjacent
  but not actually covered (tests against overreaching), completely
  unrelated (tests the retrieval-level confidence check), and vague or
  multi-hop questions (tests edge behavior).
- The eval report tracks three separate metrics rather than one blended
  score: behavior accuracy (did it answer or decline correctly),
  citation accuracy (did it cite the right source, only checked for
  questions that were actually answered and had an expected citation),
  and groundedness rate (only checked among answered questions, since
  there's nothing to judge when the system correctly declined).

**Verified**: tested the harness's orchestration and aggregation logic
directly against a hand constructed scenario with known correct answers
(including an over-answered case that should have declined, and a
wrong-citation case), and confirmed all three summary metrics matched
hand-computed expected values exactly.

## Still to come

- `feature/confidence-handling` — retrieval-level "I don't know" when
  the best match score is too weak to bother generating an answer at
  all.
- `feature/groundedness-eval` — an offline evaluation harness that
  scores whether generated answers are actually supported by their
  cited sources.
- `feature/approval-workflow` — human review before an answer is
  considered "published."
- `feature/reindexing` — adding new documents without a full rebuild
  (partially already possible via Chroma's `upsert`, this branch will
  make it a proper, tested operation).
- `feature/mcp-server` — expose the system as MCP tools, same pattern
  as TicketAI.
- `feature/tests`, `feature/docs` — full test suite and final README,
  at the end, same order as TicketAI.
