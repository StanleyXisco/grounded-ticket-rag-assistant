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

## feature/approval-workflow

**What**: `app/approval.py`, plus schema changes to `app/metadata_store.py`
(nullable `source_ticket_id`, new `source` column) and a matching update
to `app/ingestion.py`.

**Scope clarification, discussed before building**: this is an
agent-assist pattern, not a fully autonomous chatbot answering end users
directly. An IT agent asks the system a question or reviews a
system-suggested draft, the system returns an answer with citations
marked `pending`, and the agent, not the original requester, decides to
approve or reject it. This mirrors TOPdesk's own stated principle, AI
proposes, a person decides, and their actual product: an AI answer
assistant that drafts from the knowledge system, with the resolving
agent deciding whether to use it.

**The governance decision, and why it matters**: an approved answer
gets published back into the knowledge base as a new, searchable chunk,
so future similar questions can be answered directly from it, mirroring
TOPdesk's own knowledge-item-generation feature. Critically, this is
NOT indistinguishable from the original resolved-ticket data. It's
explicitly tagged `source="ai_generated_approved"` versus
`source="resolved_ticket"`, in both the vector store metadata and the
SQLite metadata store, queryable independently. Two reasons this
distinction is not just a nice-to-have:
1. Without it, the knowledge base can quietly fill with near-duplicate,
   AI-paraphrased content over time, adding noise that can hurt
   retrieval rather than help it.
2. Without it, AI-generated content silently becomes a source future AI
   generations retrieve from and build on, a feedback loop that's easy
   to miss precisely because each individual step still passed human
   review. Being able to query "show me everything that originated from
   an AI answer, not an original ticket" is what makes that loop
   auditable instead of invisible.

This was a real design gap in the first draft of this branch, caught by
asking "does approval update the knowledge base?" before writing any
code, worth recording here since it's exactly the kind of governance
thinking worth being able to explain, not just the fact that it exists.

**Verified**: tested the full lifecycle, submit two drafts, approve one
with a reviewer recorded, reject the other with a reason recorded, and
confirmed only the approved one produced a new vector store entry
(`published_chunk_id` stayed `None` for the rejected one). Also
confirmed the two source tags are independently queryable via direct
SQL.

## feature/reindexing

**What**: `app/reindexing.py`, plus the missing `delete_chunk` added to
`app/metadata_store.py` (vector_store already had one, metadata_store
didn't, so full removal wasn't actually possible end to end before this
branch).

**Key point, mostly already true before this branch**: incremental
updates already worked as a side effect of two earlier decisions,
Chroma's `add_chunk` uses upsert, and `metadata_store.record_chunk` uses
`ON CONFLICT DO UPDATE`. This branch's real contribution isn't new
plumbing, it's making "this ticket changed" and "this ticket should be
removed" into clear, named, tested entry points rather than an untested
side effect of how the storage layer happens to work.

**Verified**: tested all three states directly, initial ingest, an
update that changed the ticket's content (confirmed the vector store
count stayed at 1, proving replacement rather than duplication, while
the stored text genuinely changed), and a full removal (confirmed gone
from both the vector store and metadata store), plus confirmed calling
remove on an already-removed ticket doesn't raise.

## feature/mcp-server

**What**: `mcp_server/server.py`, four tools.

**Tool scope, decided before writing code**: `ask_knowledge_base`
(wraps `rag.ask()`, with an optional flag to submit the result for
review in the same call), `list_pending_reviews`, `approve_answer`, and
`reject_answer` (all wrapping `approval.py`). Same "few, well-scoped
tools" pattern as TicketAI, not every internal function exposed.

**Deliberately left out**: the groundedness evaluation harness. That's
a development-time check run against a known labeled test set to
validate the system, not something that belongs as a live, mid-
conversation tool call. Exposing it would be scope creep without real
benefit, it stays a script the developer runs directly, the same way
TicketAI's tests aren't exposed as tools either.

**Verified**: confirmed all four tools register correctly, then ran the
full real workflow through the actual tool functions (not just the
underlying app modules): asked a question with `submit_for_review=True`,
confirmed a review_id was assigned and the item appeared in
`list_pending_reviews`, approved it and confirmed both the status change
and the knowledge-base publishing happened correctly through this layer,
confirmed the pending list cleared afterward, and confirmed calling
`approve_answer` on a nonexistent id returns a clean error dict instead
of raising.

## feature/tests

**What**: 13 test files, 52 tests total, covering every module built so
far: vector store, metadata store, ingestion, retrieval, generation,
citations, confidence, the RAG orchestration layer, the groundedness
judge, the eval harness's own aggregation logic, the approval workflow,
re-indexing, and all four MCP tools.

**Approach**: real embeddings (which this sandbox can't download, see
the ingestion entry above) are replaced everywhere with a deterministic
fake embedding function, and the Claude API is mocked at every call
site, same philosophy as TicketAI, anyone can clone this and run the
full suite without an API key, real network access, or the actual
embedding model. `conftest.py` gives every test its own throwaway SQLite
file and throwaway Chroma directory, so tests can't leak state into each
other or touch real project data.

**Two real bugs found and fixed while writing this branch**, not just
theoretical risks, actual failures the test suite caught:

**Bug 1: `approval.py` was silently ignoring `metadata_store.DB_PATH`
changes.** The module did `from app.metadata_store import DB_PATH`,
which copies the *value* of `DB_PATH` into `approval.py`'s own
namespace at the moment it's first imported, not a live reference back
to `metadata_store`. When the test fixture repointed
`metadata_store.DB_PATH` to a fresh temp file per test, `approval.py`
never saw that change, it kept using its own frozen copy from import
time. In practice this meant review data was silently leaking between
tests that should have been fully isolated, they were actually all
hitting the same real underlying file. This is the exact same class of
bug as the `is_confident` patch-target issue from the
confidence-handling branch, but this time it was a genuine production
bug, not just a test-mocking inconvenience: anyone who tried pointing
this app at a different database file would have found `approval.py`
quietly ignoring that and writing somewhere else regardless.

**The fix, and the general lesson**: changed `from app.metadata_store
import DB_PATH` to `from app import metadata_store`, then referenced
`metadata_store.DB_PATH` at each call site instead of a bare `DB_PATH`.
The general rule this points to: for any value that might legitimately
change after import (config, paths, anything a test might need to
override), import the *module* and access the attribute through it at
call time, not `from module import name`, which freezes a copy. This is
worth remembering as a default habit, not just a one-off fix.

**Bug 2: Chroma rejects an empty metadata dict outright.** Calling
`vector_store.add_chunk(..., metadata={})` raised a `ValueError` from
Chroma itself, `"Expected metadata to be a non-empty dict"`, a real API
constraint that wasn't accounted for when the function was first
written. Fixed by having `add_chunk` substitute a minimal placeholder
(`{"_no_metadata": True}`) when given an empty dict, so every future
caller doesn't need to independently discover and work around Chroma's
specific validation rule.

**Verified**: all 52 tests pass. Both bugs above were caught specifically
because the test suite exercised multiple tests in sequence against
supposedly isolated storage, and a chunk with genuinely empty metadata,
scenarios that hadn't come up in the earlier branches' one-off manual
verification runs. This is itself worth noting as the actual value of a
real test suite over ad hoc manual checks, it catches interaction and
edge cases that a single happy-path run doesn't surface.

## feature/fastapi-service

**What**: `app/main.py`, `app/models.py`, `tests/test_api.py` (8 tests).

**Why this branch exists at all**: the original architecture plan
(`docs/architecture.md`, written before any code) called for two thin
interfaces, REST and MCP, on the same core logic, same as TicketAI. The
project went straight from the core RAG loop to MCP and this got
dropped without a deliberate decision, more drift than design. Caught
when the user asked directly what the REST API was originally supposed
to contain, worth recording that the gap was found by someone actually
checking the plan against what got built, not by a systematic review on
my end.

**What makes this different from TicketAI's API layer**: `ask()`'s
result shape genuinely varies (a declined answer has different populated
fields than a full generated answer), so `AnswerResponse` makes the
answer-specific fields `Optional` and reflects that honestly, rather
than forcing a rigid schema that doesn't match what the function
actually returns.

**Verified**: full lifecycle tested through the actual HTTP layer via
FastAPI's TestClient, healthz, ask with and without review submission,
the low-confidence decline path (confirmed generation is genuinely
skipped, not just ignored, same check as the MCP and rag-level tests),
approve (confirmed knowledge-base publishing works through this layer
too), reject, and 404s for both approve and reject on a nonexistent
review id. 60 tests pass project-wide after this branch (52 before, plus
8 new).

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
