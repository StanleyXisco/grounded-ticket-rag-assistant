# Grounded Ticket RAG Assistant

A RAG (Retrieval-Augmented Generation) system that answers IT support questions using resolved tickets as its knowledge base. Every answer comes with citations back to its actual source, a confidence check that says "I don't know" rather than guessing, and a human approval step before anything gets published.

I built this as a companion project to [TicketAI](https://github.com/StanleyXisco/ticket-triage-mcp-), my Claude API ticket triage tool. That project handles the "a ticket comes in" side. This one handles the other half: once tickets are resolved, how do you actually search and reuse that knowledge instead of solving the same problem from scratch every time.

## What it does

Ask it something like:

> "How do I fix a VPN that won't connect?"

And it retrieves the most relevant resolved tickets, then generates an answer grounded only in what it found, with citations:

```json
{
  "answer": "Clear the cached VPN credentials and have the user reconnect.",
  "citations": [{"id": "ticket-1", "text": "..."}],
  "sufficient_context": true
}
```

Ask it something the knowledge base genuinely doesn't cover, and it says so honestly instead of making something up:

```json
{
  "answer": null,
  "skipped_generation": true,
  "reason": "No sufficiently relevant chunks found in the knowledge base."
}
```

## Why I built it this way

I wanted to go past "I built a RAG demo" and into the parts that actually matter if this were real: does the answer trace back to a real source, does the system know when it doesn't know, and does a human stay in the loop before anything gets treated as authoritative. Those three things, citation validation, a confidence check, and a human approval step, are the parts I'd point to first if you asked what makes this more than a tutorial project.

## Architecture

Ingestion:

```
Resolved tickets --> Chunk & embed --> Vector store (Chroma)
                                    --> SQLite metadata
```

Query and answer:

```
Question --> Retrieve chunks --> Confident? --no--> "I don't know"
                                     |yes
                                     v
                          Generate answer (Claude, grounded)
                                     |
                          Validate citations against
                          what was actually retrieved
                                     |
                                     v
                          Pending human review
                                     |
                          Approved --> published back into
                                       the knowledge base,
                                       tagged separately from
                                       original ticket data
```

Full diagrams and the reasoning behind each piece are in [`docs/architecture.md`](docs/architecture.md) (written before any code) and [`docs/build-log.md`](docs/build-log.md) (a branch-by-branch record of what was actually built, including two real bugs found along the way).

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
```

The embedding model (`all-MiniLM-L6-v2`, local and open source) downloads automatically the first time you run anything that needs it. No other API key required.

## Loading the knowledge base

```python
import json
from app import ingestion, metadata_store

metadata_store.init_db()
with open("data/seed_tickets.json") as f:
    tickets = json.load(f)
ingestion.ingest_tickets(tickets)
```

## Running the MCP server

```bash
python -m mcp_server.server
```

To connect it to Claude Desktop, add to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "grounded-ticket-rag-assistant": {
      "command": "python",
      "args": ["-m", "mcp_server.server"],
      "cwd": "/absolute/path/to/grounded-ticket-rag-assistant",
      "env": { "ANTHROPIC_API_KEY": "sk-ant-..." }
    }
  }
}
```

Four tools are exposed: `ask_knowledge_base`, `list_pending_reviews`, `approve_answer`, `reject_answer`. The groundedness evaluation harness is deliberately not exposed as a tool, it's a developer-only check, run directly, not something that belongs in a live conversation.

## Running the REST API

```bash
uvicorn app.main:app --reload
```

```bash
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "How do I fix a VPN connection issue?", "submit_for_review": true}'

curl http://localhost:8000/reviews/pending

curl -X POST http://localhost:8000/reviews/1/approve \
  -H "Content-Type: application/json" \
  -d '{"reviewer": "your-name"}'
```

Same four operations as the MCP server, `ask`, `list pending`, `approve`, `reject`, reachable over HTTP instead of through an AI assistant. Both interfaces call straight into the same `app/rag.py` and `app/approval.py`, neither one duplicates any logic, so they can't drift out of sync with each other. Interactive docs at `http://localhost:8000/docs`.

## Running the evaluation harness

```python
import json
from app.eval import run_evaluation

with open("data/eval_questions.json") as f:
    questions = json.load(f)
report = run_evaluation(questions)
print(report["summary"])
```

This runs a labeled set of 12 test questions through the full pipeline and produces measurable accuracy figures, behavior accuracy (did it answer or decline correctly), citation accuracy, and a groundedness rate, judged by an independent Claude call, not self-reported by the same call that generated the answer.

## Running the tests

```bash
pytest -v
```

60 tests, everything mocked (the embedding model and the Claude API), so the full suite runs offline without needing your API key or the real model downloaded.

## Design decisions worth calling out

**Local embeddings over a commercial API.** The whole project only ever needs `ANTHROPIC_API_KEY`, nothing else, so anyone can clone it and run it. The real tradeoff: a commercial embedding model like Voyage AI would likely retrieve more accurately. Deliberate, not an oversight.

**Chroma over raw FAISS.** Chroma supports clean incremental updates (`upsert`), which is what makes adding or updating a single ticket possible without rebuilding the whole index. FAISS's default index types are more built for "build once, query many times."

**One ticket, one chunk.** A resolved ticket is already a short, coherent unit. Chunking here is closer to formatting (combining subject, description, and resolution into one clean passage) than splitting a long document.

**Grounding enforced through the prompt, and then checked, not trusted.** Claude is instructed to answer only from retrieved passages and to self-report whether it had enough context. Separately, every citation it reports gets checked against what was actually retrieved, catching hallucinated or malformed citations rather than trusting the self-report.

**Two confidence checks, not one.** A cheap retrieval-level distance check runs before generation (catches "nothing in the knowledge base is even close"), and Claude's own self-report catches a subtler case (retrieved chunks that are topically similar but don't actually answer the specific question). Neither makes the other redundant.

**Approved answers get published, but tagged separately.** An approved answer becomes a new, searchable chunk, tagged `source="ai_generated_approved"`, distinct from `source="resolved_ticket"`. Without that distinction, the knowledge base could quietly fill with AI-paraphrased duplicates, or become a feedback loop where AI-generated content feeds future AI generations with no new ground truth entering. Being able to query which is which is what makes that auditable instead of invisible.

## Known limitations, stated honestly

- **The confidence distance threshold is an untuned placeholder.** It was chosen without real embeddings or real evaluation data, since this project was built in an environment that couldn't download the actual model. It needs empirical tuning once run with real data.
- **The local embedding model trades quality for reproducibility.** Documented as a deliberate choice, not a limitation to be surprised by.
- **The eval set is 12 questions.** Enough to demonstrate the harness works and to catch obvious regressions, not enough to be a statistically rigorous benchmark.
- **No auth on either interface.** Fine for local use, not for anything shared.

## Repo history

Built branch by branch, same as TicketAI: `feature/ingestion` → `feature/retrieval-generation` → `feature/citations` → `feature/confidence-handling` → `feature/groundedness-eval` → `feature/approval-workflow` → `feature/reindexing` → `feature/mcp-server` → `feature/tests` → `feature/fastapi-service` → `feature/docs`, each merged into `main` once it worked, with a documentation commit alongside every feature commit. See `docs/build-log.md` for the reasoning behind each one, including two real bugs the test suite caught, and a real gap between the original plan and what actually got built (the REST API was scoped from the start but didn't get built until near the end, caught and closed out before calling this finished).
