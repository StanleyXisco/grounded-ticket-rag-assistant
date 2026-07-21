# KnowledgeBot — System Architecture

Working title, to be confirmed once we start the first build branch. This
document captures the design we scoped out before writing any code, the
same way TicketAI's README captured its design decisions.

## What this is

A RAG (Retrieval-Augmented Generation) system that answers questions by
retrieving relevant knowledge chunks and generating a grounded answer with
citations, rather than answering from the model's memory alone. Built to
demonstrate depth beyond "I built a RAG demo": it includes an evaluation
harness that measures whether answers are actually grounded in their
sources, a human approval step before anything is published, and a
confidence threshold that makes it say "I don't know" rather than guess.

It connects directly to TicketAI: resolved tickets from that project
become the knowledge base this system retrieves from, mirroring TOPdesk's
own "AI knowledge item generation" feature, where a resolved ticket
becomes a searchable knowledge article.

## Part 1 — Ingestion pipeline

How documents get into the system.

```
 Documents                Chunk and embed              Vector store
 (resolved tickets   -->  (split into        -->        (Chroma, embeddings)
  from TicketAI)           passages,
                           generate vectors)                    |
                                                                 v
                                                          SQLite metadata
                                                     (source, status, ids)
```

- **Documents**: resolved tickets from TicketAI, reused as the knowledge
  source. Each one is treated as a candidate knowledge article.
- **Chunk and embed**: text is split into smaller passages, each turned
  into a vector embedding using a local, open source embedding model (no
  external API key needed beyond `ANTHROPIC_API_KEY`, keeping the project
  fully runnable offline for testing, the same philosophy as TicketAI's
  mocked test suite).
- **Vector store**: embeddings are stored in Chroma, chosen specifically
  over raw FAISS because Chroma supports adding and updating individual
  entries cleanly, which is what makes incremental re-indexing possible
  without a full rebuild.
- **SQLite metadata**: alongside the vectors, SQLite holds each chunk's
  source document, publish status (draft, pending, approved), and ids,
  the same pattern TicketAI used for its data layer.

## Part 2 — Query and answer flow

What happens when someone asks a question.

```
                        Question
                   (via API or MCP tool)
                            |
                            v
                     Retrieve chunks
                  (top matches, scored)
                            |
              +-------------+-------------+
              |                           |
        Low confidence               Generate answer
       (weak match score)            (Claude, grounded
              |                       in retrieved chunks,
              v                       with citations)
        "I don't know"                     |
                                            v
                                  Cited, pending review
                                            |
                                            v
                                   Human approves or
                                      rejects
                                            |
                                            v
                                   Published answer
```

- **Question**: comes in through either interface, a REST API endpoint or
  an MCP tool, same dual-interface pattern as TicketAI.
- **Retrieve chunks**: the question is embedded with the same model used
  during ingestion, then matched against the vector store for the top
  scoring chunks.
- **Confidence check**: if the best match score falls below a threshold,
  the system returns "I don't know" instead of forcing an answer from
  weak or irrelevant context. This is the safeguard against hallucination
  when the knowledge base genuinely doesn't cover something.
- **Generate answer**: if the match is strong enough, Claude generates an
  answer using only the retrieved chunks as context, with the system
  prompt instructing it to cite which chunk(s) support each claim.
- **Pending review**: the generated answer is stored with a "pending"
  status, not shown to end users yet.
- **Human approval**: a person reviews the pending answer and its
  citations, then approves or rejects it. Only approved answers become
  "published" and usable. This mirrors TOPdesk's own stated principle,
  AI proposes, a person decides.

## Where the evaluation harness fits

Separate from the live query flow above, a groundedness evaluation
harness runs offline: a batch of test questions (with known correct
answers) gets run through the full pipeline, and each generated answer is
scored on whether it's actually supported by its cited chunks, not just
plausible sounding. This produces a measurable accuracy number, the same
kind of claim TOPdesk makes about their own AI-generated knowledge items
(cited at 90 to 95 percent accurate in their published case study).

## Interfaces

Two thin interfaces sit on top of one shared core, exactly like TicketAI:

- **REST API** (FastAPI): endpoints for asking a question, listing
  pending approvals, and approving or rejecting an answer.
- **MCP server**: the same operations exposed as callable tools, so an
  AI assistant can ask the knowledge base, check pending approvals, or
  approve an answer directly as part of a conversation.

Neither interface contains any retrieval or generation logic itself, both
call into the same core modules, so they can never drift out of sync with
each other.

## Key decisions and reasoning

| Decision | Choice | Why |
|---|---|---|
| Embedding model | Local, open source | Keeps the project runnable with only `ANTHROPIC_API_KEY`, no second API key or cost, fully testable offline |
| Vector store | Chroma | Supports clean incremental add/update, unlike raw FAISS, which is what makes re-indexing without a full rebuild possible |
| Knowledge source | TicketAI's resolved tickets | Connects both projects into one coherent story instead of two unrelated demos, and mirrors TOPdesk's own resolved-ticket-to-knowledge-item feature |
| Metadata store | SQLite | Same pattern as TicketAI, no separate database server needed |

## Known limitations, to state honestly if asked

- The local embedding model will have lower retrieval quality than a
  commercial option like Voyage AI. Worth naming as a deliberate
  tradeoff for reproducibility, not an oversight, and worth mentioning
  Voyage as the natural upgrade path for production use.
- TicketAI's existing test tickets are thin as a knowledge base on their
  own. This needs to be seeded with a reasonable number of realistic
  resolved-ticket examples before the system has enough real content to
  meaningfully test retrieval against.
- Groundedness scoring will initially be a first pass, not a
  research-grade evaluation methodology. Worth being upfront about that
  distinction rather than overstating its rigor.
