# KnowledgeBot

A RAG (Retrieval-Augmented Generation) system that answers questions using
resolved tickets from TicketAI as its knowledge base, with citations, a
confidence threshold, and a human approval step before anything is
published.

See `docs/architecture.md` for the full design, and `docs/build-log.md`
for a running record of what's been built and why, including decisions
made along the way that weren't in the original plan.

## Status: in progress

Built and verified so far:
- **Ingestion**: resolved tickets are formatted, embedded (local model),
  and stored in both a vector store (Chroma) and metadata store (SQLite).
- **Retrieval and generation**: the core RAG loop, a question is
  embedded, matched against stored chunks, and Claude generates an
  answer grounded only in what was retrieved.
- **Citation validation**: every citation Claude reports is independently
  checked against what was actually retrieved, catching hallucinated or
  malformed citations rather than trusting them silently.
- **Confidence handling**: a cheap retrieval-level check runs before
  generation, skipping the API call entirely and returning "I don't
  know" if nothing relevant was found, complementing the generation-level
  check Claude performs on its own.
- **Groundedness evaluation**: an independent Claude "judge" call checks
  whether each generated answer's claims are actually supported by its
  cited source, run against a labeled set of 12 test questions to
  produce measurable accuracy figures, not just a claim that the system
  works.
- **Human approval workflow**: draft answers are reviewed by an IT agent
  before anything is published, an agent-assist pattern, not a fully
  autonomous chatbot. Approved answers are published back into the
  knowledge base as new chunks, explicitly tagged separately from
  original resolved-ticket data, so the two sources stay independently
  auditable rather than silently blending together over time.
- **Incremental re-indexing**: a ticket can be updated or removed from
  the knowledge base without rebuilding anything else, tested directly
  against both storage layers.
- **MCP server**: the knowledge base and approval workflow are exposed
  as four callable tools (ask, list pending, approve, reject), same
  dual-interface pattern as TicketAI. The evaluation harness is
  deliberately not exposed, it's a developer-only tool.
- **Full test suite**: 52 tests across every module, all embeddings and
  Claude API calls mocked so the suite runs offline without any API key
  or the real embedding model. Writing this suite surfaced and fixed two
  real bugs, see `docs/build-log.md` for the full writeup.

Still to come: a final documentation pass.

