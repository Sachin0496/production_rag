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
- **LLM:** Azure OpenAI, OpenAI, Groq, Ollama, or a custom OpenAI-compatible gateway
- **Async:** Celery + Redis for ingestion
- **Infra:** Docker Compose (API, worker, Qdrant, PostgreSQL, Redis)

---

## Provider configuration

Configure the chat and embedding providers independently in `.env`. For an
OpenAI-compatible chat endpoint, use the following settings.

```env
LLM_PROVIDER=openai                        # openai, groq, ollama, or custom
OPENAI_BASE_URL=https://your-endpoint/v1   # OpenAI, Groq, Ollama, or custom
OPENAI_API_KEY=your_api_key
LLM_MODEL=gpt-4o-mini
```

Embeddings default to a local Sentence-Transformers model
(`BAAI/bge-small-en-v1.5`, 384-dim) so ingestion needs **no API key**. Set
`EMBEDDING_PROVIDER=openai` to use an OpenAI-compatible `/embeddings` endpoint
instead. If you change the embedding model, update `EMBEDDING_DIM` to match and
use a new Qdrant collection, then re-ingest your repositories.

### Azure OpenAI

To use Azure chat with the default local embeddings, set the following values.
Use your resource's HTTPS root and the deployment name from Azure. The SDK adds
the deployment path and API version to each request.

```env
LLM_PROVIDER=azure
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com
AZURE_OPENAI_API_KEY=your_resource_key
AZURE_OPENAI_API_VERSION=2024-10-21
AZURE_OPENAI_CHAT_DEPLOYMENT=your-chat-deployment
```

To use Azure for ingestion and search, set the shared endpoint, key and API
version above, then configure an embedding deployment. You can keep your
existing chat provider and omit `AZURE_OPENAI_CHAT_DEPLOYMENT` in that case.

```env
EMBEDDING_PROVIDER=azure
AZURE_OPENAI_EMBEDDING_DEPLOYMENT=your-embedding-deployment
EMBEDDING_DIM=1536
```

The API version and dimension are examples. Choose a version supported by your
resource and match the dimension to your deployment's output. Restart both
the API and the ingestion worker after updating their environment.

---

## Quick start (Docker)

```bash
cp .env.example .env          # then configure your providers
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

- RAG evaluation (RAGAS/DeepEval), hybrid search, and auth are scoped for later;
  the schema and payloads already leave room for them.
- Ingestion indexes the default branch at clone time; it is not yet incremental.
- Embedded Qdrant mode is single-process (local/demo); use the Qdrant server for
  the API + Celery worker running as separate processes.

## License

MIT — see [LICENSE](LICENSE).
