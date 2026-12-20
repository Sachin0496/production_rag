# DocuMind RAG — GitHub Repository Understanding Assistant

A production-style Retrieval-Augmented Generation backend that ingests an entire
GitHub repository — source code, docs, config, issues, pull requests, commits,
contributors and releases — and answers real developer questions about it with
grounded, cited answers.

This is **not** a "chat with a PDF" clone. It pairs semantic retrieval with
structured analyzers so it can answer both kinds of questions:

| Question | How it's answered |
| --- | --- |
| "Where is authentication handled?" | semantic search over code |
| "Explain this project for a beginner." | retrieval over README/docs/code |
| "Which past PRs solved similar bugs?" | semantic search over PRs |
| "What files should I edit for issue #123?" | issue → code retrieval + grounded plan |
| "Find beginner-friendly / stale / meaningful issues." | issue triage analyzer |
| "Is this repo actively maintained?" | maintenance analyzer (commit/release cadence) |
| "Which files are important?" | importance analyzer (entry points, manifests, size) |
| "What is the coding style?" | style analyzer (lint/format configs + conventions) |
| "What tests should I run?" | test-discovery analyzer |

Built with **FastAPI · LangChain · Qdrant · PostgreSQL · Redis/Celery** on the
backend and **Next.js · TypeScript · Tailwind** on the frontend.

---

## Architecture

```
GitHub URL
  → GitHub REST API (issues / PRs / contributors / commits / releases)  ─┐
  → shallow git clone (code / docs / config / license / contributing)    ─┤→ Celery ingest task
                                                                          │
  parse → clean → code-aware chunk → embed ──→ Qdrant (typed payloads)    │
                              └────────── structured rows ──→ PostgreSQL ◄─┘

Question  → /chat → retrieve (Qdrant, content-type filter) → rerank → grounded answer + citations
Analytical → /repos/{id}/{maintenance|issues|style|important-files|tests} → analyzers (PostgreSQL)
```

Every chunk's Qdrant payload is tagged with a `content_type`
(`code | doc | config | issue | pr | commit_msg | release_note`) so retrieval can
be scoped, and PostgreSQL holds the relational facts the analyzers need.

See [docs/architecture.md](docs/architecture.md) for detail.

---

## Tech stack

- **Backend:** FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic
- **Retrieval:** Qdrant, LangChain text splitters, Sentence-Transformers embeddings, cross-encoder reranker
- **LLM:** any OpenAI-compatible endpoint (OpenAI, Groq, Ollama, or a custom gateway)
- **Async:** Celery + Redis for ingestion
- **Infra:** Docker Compose (API, worker, Qdrant, PostgreSQL, Redis)

---

## Provider configuration

Everything LLM-related goes through one OpenAI-compatible client. Switch
providers by changing three variables — no code changes:

```env
OPENAI_BASE_URL=https://your-endpoint/v1   # OpenAI, Groq, Ollama, or custom
OPENAI_API_KEY=your_api_key
LLM_MODEL=gpt-4o-mini
```

Embeddings default to a local Sentence-Transformers model
(`BAAI/bge-small-en-v1.5`, 384-dim) so ingestion needs **no API key**. Set
`EMBEDDING_PROVIDER=openai` to use an OpenAI-compatible `/embeddings` endpoint
instead. If you change the embedding model, update `EMBEDDING_DIM` to match and
re-create the Qdrant collection.

---

## Quick start (Docker)

```bash
cp .env.example .env          # then edit OPENAI_* for your LLM endpoint
docker compose up --build
```

This starts the API (`:8000`), the ingestion worker, Qdrant, PostgreSQL, and
Redis. Tables and the Qdrant collection are created automatically on startup.

```bash
# 1. Ingest a repository (returns a repo_id; ingestion runs in the background)
curl -X POST localhost:8000/repos/ingest \
  -H 'content-type: application/json' \
  -d '{"url": "https://github.com/tiangolo/fastapi"}'

# 2. Poll until status is "ready"
curl localhost:8000/repos/<repo_id>

# 3. Ask a grounded question
curl -X POST localhost:8000/chat \
  -H 'content-type: application/json' \
  -d '{"repo_id": "<repo_id>", "question": "Where is request validation handled?"}'

# 4. Use the analyzers
curl localhost:8000/repos/<repo_id>/maintenance
curl 'localhost:8000/repos/<repo_id>/issues?filter=beginner'
```

Interactive API docs: <http://localhost:8000/docs>.

---

## Local development (without Docker)

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Point .env at local services, then:
uvicorn app.main:app --reload                 # API
celery -A app.workers.celery_app.celery worker --loglevel=info   # worker

# Or ingest synchronously, no broker needed:
python ../scripts/reingest.py https://github.com/owner/repo
```

A `GITHUB_TOKEN` is optional but recommended — it raises the GitHub API rate
limit from ~60 to ~5000 requests/hour.

### Run without Docker (server-less)

The backend can run with no external services — SQLite for metadata, embedded
Qdrant for vectors, local embeddings, and in-process ingestion:

```bash
cd backend
DATABASE_URL="sqlite:///./local.db" \
QDRANT_LOCATION=":memory:" \
EMBEDDING_PROVIDER=local \
INGEST_MODE=thread \
PYTHONPATH=. uvicorn app.main:app --port 8000
```

Or run the whole pipeline against a repo in one shot (no server, no keys):

```bash
cd backend
python ../scripts/e2e_smoke.py https://github.com/pallets/click
```

`scripts/e2e_smoke.py` ingests a real repository and prints retrieval results
plus every analyzer — a fast smoke test of the full system.

## Frontend

A Next.js app under `frontend/` provides the dashboard (ingest + repo list) and
a per-repository workspace with **Chat** (grounded answers + citation cards),
**Issues** (beginner / stale / meaningful triage), and **Insights**
(maintenance, important files, coding style, tests).

```bash
cd frontend
cp .env.local.example .env.local      # point NEXT_PUBLIC_API_URL at the backend
npm install
npm run dev                            # http://localhost:3000
```

`NEXT_PUBLIC_API_URL` is read at build time; set it before `npm run build` for
production.

---

## API summary

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Liveness check |
| `POST` | `/repos/ingest` | Queue a repository for ingestion |
| `GET` | `/repos` | List ingested repositories |
| `GET` | `/repos/{id}` | Repository detail + ingestion status |
| `POST` | `/chat` | Grounded, cited Q&A over a repository |
| `GET` | `/repos/{id}/issues?filter=` | Triage issues (`beginner`/`stale`/`meaningful`) |
| `POST` | `/repos/{id}/issues/{n}/edit-plan` | Files to edit for an issue, grounded in code |
| `GET` | `/repos/{id}/maintenance` | Maintenance verdict + signals |
| `GET` | `/repos/{id}/important-files` | Most important files to read first |
| `GET` | `/repos/{id}/style` | Detected formatters/linters/conventions |
| `GET` | `/repos/{id}/tests` | How to run the project's tests |

Full request/response examples: [docs/api.md](docs/api.md).

---

## Testing

```bash
cd backend
pytest          # unit + API tests (in-memory SQLite, no external services)
ruff check .    # lint
mypy app        # type-check
```

---

## Evaluate retrieval with Ragas

Measure how often saved `/chat` results cite the sources you expect. The scorer
runs offline on labeled JSONL records. It uses no model, API key or database.
Install Ragas in its own environment to keep the backend dependencies unchanged.

```bash
# From the repository root
python -m venv evals/.venv
source evals/.venv/bin/activate  # PowerShell users can run evals/.venv/Scripts/Activate.ps1
python -m pip install -r evals/requirements.txt
python evals/score_retrieval.py evals/example.jsonl
python -m unittest discover -s evals
```

For your own run, save one JSON object per question. Copy the `sources` array
from the response and add `question` and a nonempty `expected_sources` list.
IDs must match exactly. Use the repository-relative `file_path` for files and
the GitHub `url` for issues, pull requests, commits and releases. Extra response
fields are ignored. The included example uses synthetic retrieval results.

```json
{"question":"Where is auth handled?","expected_sources":["app/auth.py"],"sources":[{"file_path":"app/auth.py"},{"file_path":"README.md"}]}
```

This example scores 0.5 precision and 1.0 recall. Ragas compares unique source
IDs, so multiple chunks of the same file count once. Empty results score zero
on both metrics. The JSON report lists missing and unexpected sources and
averages each metric equally across questions. These scores measure source
coverage and exclude answer quality and ranking.

Ragas 0.4.4 warns that its ID-based metric imports will be removed in 1.0.
Keep the evaluation dependency pinned until replacement metrics are available.

---

## Database migrations

The app creates tables on startup for zero-config dev. For production schema
evolution, use Alembic (wired to the ORM models):

```bash
cd backend
alembic revision --autogenerate -m "init"
alembic upgrade head
```

---

## Security notes

- Only `.env.example` is committed; real secrets live in `.env` (git-ignored).
- Upload/clone size is capped (`MAX_REPO_MB`); binary and vendored paths are skipped.
- The LLM is never allowed to answer without retrieved context — it refuses instead.
- Add authentication and rate limiting before any public deployment.

---

## Known limitations & roadmap

- Answer-quality evaluation, hybrid search and authentication remain on the roadmap.
- Ingestion indexes the default branch at clone time; it is not yet incremental.
- Embedded Qdrant mode is single-process (local/demo); use the Qdrant server for
  the API + Celery worker running as separate processes.

## License

MIT — see [LICENSE](LICENSE).
