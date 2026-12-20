# Architecture

DocuMind RAG is a backend that turns a GitHub repository into an answerable
knowledge base. It combines two complementary capabilities:

1. **Semantic RAG** — embed code/docs/issues/PRs into Qdrant and answer natural
   questions with grounded, cited responses.
2. **Structured analyzers** — query relational facts in PostgreSQL to answer
   analytical questions (maintenance, importance, issue triage, style, tests)
   that semantic search alone cannot.

## Layers

```
app/
  core/        settings, structured logging, typed errors, shared enums
  db/          SQLAlchemy models, session, Alembic migrations
  schemas/     Pydantic request/response DTOs
  ingestion/   clone + GitHub API -> load -> clean -> chunk -> embed -> store
  retrieval/   Qdrant vector store, retriever, cross-encoder reranker, filters
  generation/  Azure OpenAI and OpenAI-compatible clients, prompts, grounded answers
  analysis/    maintenance, importance, issue triage, style, test discovery
  workers/     Celery app + ingestion task
  api/         dependency providers + route handlers
```

Each layer depends only on the layers beneath it. The API wires concrete
implementations together through small factory functions (`get_retriever`,
`get_answer_builder`, `get_embeddings`, …), which keeps handlers thin and makes
the pieces easy to fake in tests.

## Ingestion pipeline

1. **Clone** — shallow `git clone --depth 1` into a sandboxed work dir; vendored
   directories, binaries, and oversized files are skipped.
2. **GitHub API** — fetch issues, pull requests, contributors, recent commits,
   and releases (token optional; rate limits handled gracefully).
3. **Chunk** — code is split with LangChain's language-aware recursive splitter;
   every chunk is located back in the source so `start_line`/`end_line` stay
   accurate for citations. Issue/PR/commit/release text is split as plain text.
4. **Embed** — local Sentence-Transformers by default (no API key), an Azure
   OpenAI deployment, or an OpenAI-compatible endpoint.
5. **Store** — vectors + typed payloads to Qdrant; relational rows
   (files, issues, PRs, contributors, commits, releases, chunk pointers) to
   PostgreSQL.

Ingestion is idempotent: re-ingesting a repository clears its prior vectors and
rows first. It runs on Celery, but `scripts/reingest.py` and the pipeline's
synchronous entry point allow running it inline.

## Retrieval & generation

- The retriever embeds the query, vector-searches within the repo (filtered by
  `content_type`), de-duplicates near-identical hits, and optionally reranks the
  candidates with a cross-encoder before returning the top chunks.
- The answer builder renders the chunks into a numbered, labeled context block,
  calls the LLM with a strict grounded-answer system prompt, and returns the
  answer plus structured citations. **With no retrieved context it refuses**
  rather than letting the model answer from memory.

## Data stores

- **Qdrant** — one collection for all repos; queries always carry a `repo_id`
  payload filter. Keyword indexes on `repo_id`, `content_type`, and `file_path`.
- **PostgreSQL** — the structured source of truth for analyzers, plus chat
  history (`conversations`/`messages`) and cached analyzer output (`analyses`).
