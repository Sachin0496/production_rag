# Production-Style RAG Knowledge Assistant

## Project Name

**DocuMind RAG**

A semi-professional Retrieval-Augmented Generation system built with **LangChain + Qdrant** that allows users to upload documents, index them into a vector database, and ask grounded questions with citations.

This project should not be built like a basic “chat with PDF” app. It should be structured like a real internal knowledge assistant used inside a company or college lab.

---

## 1. Project Goal

Build a clean, production-style RAG application with:

- Document upload
- Text extraction
- Chunking
- Embedding generation
- Qdrant vector storage
- Semantic retrieval
- Optional metadata filtering
- Optional reranking
- LLM answer generation
- Source citations
- Chat history
- Evaluation support
- Docker-based setup
- Proper `.env`, `.env.example`, and `.gitignore`

---

## 2. Core Tech Stack

### Backend

```txt
Python
FastAPI
LangChain
Qdrant
PostgreSQL
Redis
Celery / RQ
Pydantic
SQLAlchemy
Docker
```

### AI / Retrieval Layer

```txt
OpenAI / Gemini / Groq / Ollama
Sentence Transformers / OpenAI Embeddings
Qdrant Vector Database
Cross-Encoder Reranker
LangChain Retrievers
```

### Frontend

```txt
Next.js
React
TypeScript
Tailwind CSS
shadcn/ui
Axios / TanStack Query
```

For a simpler MVP, Streamlit is acceptable, but for a semi-professional project, prefer **FastAPI + Next.js**.

---

## 3. What Makes This Better Than a Basic RAG Project

A weak RAG project:

```txt
Upload PDF → Ask Question → LLM Answer
```

A stronger project:

```txt
Upload Docs
→ Async Processing
→ Clean Chunking
→ Embeddings
→ Qdrant Storage
→ Metadata-Aware Retrieval
→ Reranking
→ Grounded LLM Answer
→ Citations
→ Evaluation
→ Logs and Observability
```

This shows that you understand not just LangChain, but also backend engineering, retrieval quality, production hygiene, and AI system design.

---

## 4. System Architecture

```mermaid
flowchart TD
    A[User Uploads Document] --> B[FastAPI Upload Endpoint]
    B --> C[Store File Temporarily]
    C --> D[Async Ingestion Worker]

    D --> E[Document Parser]
    E --> F[Text Cleaning]
    F --> G[Chunking Pipeline]
    G --> H[Embedding Model]

    H --> I[Qdrant Vector DB]
    G --> J[PostgreSQL Metadata DB]

    K[User Asks Question] --> L[FastAPI Chat Endpoint]
    L --> M[Query Rewriter Optional]
    M --> N[Retriever]

    N --> I
    I --> O[Top-K Candidate Chunks]
    O --> P[Reranker Optional]
    P --> Q[Context Builder]

    Q --> R[LLM]
    R --> S[Answer with Citations]
    S --> T[Frontend Chat UI]
```

---

## 5. Recommended Folder Structure

```txt
documind-rag/
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── routes/
│   │   │   │   ├── documents.py
│   │   │   │   ├── chat.py
│   │   │   │   ├── health.py
│   │   │   │   └── evaluation.py
│   │   │   └── deps.py
│   │   │
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   ├── logging.py
│   │   │   └── security.py
│   │   │
│   │   ├── db/
│   │   │   ├── session.py
│   │   │   ├── models.py
│   │   │   └── migrations/
│   │   │
│   │   ├── ingestion/
│   │   │   ├── loaders.py
│   │   │   ├── cleaners.py
│   │   │   ├── chunking.py
│   │   │   ├── embeddings.py
│   │   │   └── pipeline.py
│   │   │
│   │   ├── retrieval/
│   │   │   ├── qdrant_client.py
│   │   │   ├── retriever.py
│   │   │   ├── reranker.py
│   │   │   └── filters.py
│   │   │
│   │   ├── generation/
│   │   │   ├── llm.py
│   │   │   ├── prompts.py
│   │   │   └── answer_builder.py
│   │   │
│   │   ├── evaluation/
│   │   │   ├── ragas_eval.py
│   │   │   └── test_questions.py
│   │   │
│   │   ├── workers/
│   │   │   └── tasks.py
│   │   │
│   │   └── main.py
│   │
│   ├── tests/
│   │   ├── test_chunking.py
│   │   ├── test_retrieval.py
│   │   └── test_api.py
│   │
│   ├── Dockerfile
│   ├── requirements.txt
│   └── pyproject.toml
│
├── frontend/
│   ├── app/
│   │   ├── dashboard/
│   │   ├── chat/
│   │   └── documents/
│   ├── components/
│   ├── lib/
│   ├── package.json
│   └── next.config.js
│
├── docs/
│   ├── architecture.md
│   ├── api.md
│   └── evaluation.md
│
├── scripts/
│   ├── seed_qdrant.py
│   └── reset_db.py
│
├── .env.example
├── .gitignore
├── docker-compose.yml
├── README.md
└── LICENSE
```

---

## 6. Environment Variables Best Practices

Never commit real secrets. Commit only `.env.example`.

### `.env.example`

```env
# Application
APP_NAME=DocuMind RAG
APP_ENV=development
DEBUG=true
API_HOST=0.0.0.0
API_PORT=8000

# Frontend
NEXT_PUBLIC_API_URL=http://localhost:8000

# LLM Provider
LLM_PROVIDER=openai
OPENAI_API_KEY=your_openai_api_key_here
GEMINI_API_KEY=your_gemini_api_key_here
GROQ_API_KEY=your_groq_api_key_here

# Embeddings
EMBEDDING_PROVIDER=openai
EMBEDDING_MODEL=text-embedding-3-small

# For local embeddings
LOCAL_EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2

# Qdrant
QDRANT_URL=http://localhost:6333
QDRANT_API_KEY=
QDRANT_COLLECTION_NAME=documind_chunks

# PostgreSQL
POSTGRES_USER=documind
POSTGRES_PASSWORD=documind_password
POSTGRES_DB=documind_db
DATABASE_URL=postgresql://documind:documind_password@postgres:5432/documind_db

# Redis
REDIS_URL=redis://redis:6379/0

# File Storage
UPLOAD_DIR=./storage/uploads
MAX_UPLOAD_MB=25

# Retrieval Settings
DEFAULT_TOP_K=8
RERANK_TOP_K=5
CHUNK_SIZE=800
CHUNK_OVERLAP=120

# Security
JWT_SECRET_KEY=change_this_in_production
ACCESS_TOKEN_EXPIRE_MINUTES=60

# Observability Optional
LANGCHAIN_TRACING_V2=false
LANGCHAIN_API_KEY=
LANGCHAIN_PROJECT=documind-rag
```

### Important Rules

- `.env` should exist only locally.
- `.env.example` should be committed.
- Production secrets should be stored in the deployment platform’s secret manager.
- Never hardcode API keys inside Python, JavaScript, Dockerfiles, or notebooks.
- Rotate keys immediately if they are accidentally committed.

---

## 7. `.gitignore`

Use a strong `.gitignore` from day one.

```gitignore
# Environment files
.env
.env.*
!.env.example

# Python
__pycache__/
*.py[cod]
*.pyo
*.pyd
.Python
venv/
.venv/
env/
ENV/
pip-wheel-metadata/
.pytest_cache/
.mypy_cache/
.ruff_cache/
.coverage
htmlcov/
dist/
build/
*.egg-info/

# Node / Next.js
node_modules/
.next/
out/
npm-debug.log*
yarn-debug.log*
yarn-error.log*
pnpm-debug.log*
.vercel/

# Local storage
storage/
uploads/
tmp/
temp/
*.sqlite3
*.db

# Vector DB local data
qdrant_storage/

# Logs
logs/
*.log

# OS files
.DS_Store
Thumbs.db

# IDE files
.vscode/
.idea/

# Jupyter
.ipynb_checkpoints/

# Docker
docker-compose.override.yml

# Secrets / certificates
*.pem
*.key
*.crt
secrets/
```

---

## 8. Docker Compose

Use Docker Compose so the project can be started easily.

### `docker-compose.yml`

```yaml
version: "3.9"

services:
  backend:
    build:
      context: ./backend
      dockerfile: Dockerfile
    container_name: documind_backend
    ports:
      - "8000:8000"
    env_file:
      - .env
    depends_on:
      - qdrant
      - postgres
      - redis
    volumes:
      - ./backend:/app
      - ./storage:/app/storage
    command: uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

  frontend:
    build:
      context: ./frontend
    container_name: documind_frontend
    ports:
      - "3000:3000"
    environment:
      - NEXT_PUBLIC_API_URL=http://localhost:8000
    depends_on:
      - backend
    volumes:
      - ./frontend:/app
      - /app/node_modules

  qdrant:
    image: qdrant/qdrant:latest
    container_name: documind_qdrant
    ports:
      - "6333:6333"
      - "6334:6334"
    volumes:
      - ./qdrant_storage:/qdrant/storage

  postgres:
    image: postgres:16
    container_name: documind_postgres
    restart: always
    environment:
      POSTGRES_USER: documind
      POSTGRES_PASSWORD: documind_password
      POSTGRES_DB: documind_db
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data

  redis:
    image: redis:7
    container_name: documind_redis
    ports:
      - "6379:6379"

volumes:
  postgres_data:
```

---

## 9. Backend Dockerfile

### `backend/Dockerfile`

```dockerfile
FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

---

## 10. Backend Requirements

### `backend/requirements.txt`

```txt
fastapi
uvicorn[standard]
python-dotenv
pydantic
pydantic-settings

langchain
langchain-community
langchain-openai
langchain-qdrant

qdrant-client

sqlalchemy
alembic
psycopg2-binary

redis
celery

pypdf
python-docx
unstructured
beautifulsoup4
trafilatura

sentence-transformers
transformers
torch

httpx
python-multipart

ragas
deepeval

pytest
ruff
mypy
```

Install only what you actually use. Avoid bloated dependencies in the final production version.

---

## 11. Frontend Best Practices

The frontend should include:

```txt
/dashboard
/documents
/chat
/evaluation
/settings
```

Recommended UI components:

- Upload card
- Processing status badge
- Document table
- Chat panel
- Source citation cards
- Retrieval debug drawer
- Evaluation dashboard

Do not hide citations. A RAG answer without citations is not trustworthy.

---

## 12. Document Ingestion Pipeline

```mermaid
flowchart LR
    A[Upload File] --> B[Validate File Type]
    B --> C[Extract Text]
    C --> D[Clean Text]
    D --> E[Split into Chunks]
    E --> F[Attach Metadata]
    F --> G[Generate Embeddings]
    G --> H[Store in Qdrant]
    F --> I[Store Metadata in PostgreSQL]
```

### Supported File Types

Start with:

```txt
PDF
TXT
Markdown
DOCX
```

Then add:

```txt
HTML
Web URLs
CSV
Notion export
GitHub repo docs
```

---

## 13. Chunking Best Practices

Bad chunking destroys RAG quality.

Recommended defaults:

```txt
chunk_size = 800
chunk_overlap = 120
```

Better approach:

- Split by headings first.
- Preserve page numbers.
- Preserve section titles.
- Avoid cutting tables randomly.
- Avoid tiny useless chunks.
- Avoid very large chunks that waste context.
- Store chunk order for reconstruction.

### Chunk Metadata

Each chunk should contain:

```json
{
  "chunk_id": "uuid",
  "document_id": "uuid",
  "file_name": "ml_notes.pdf",
  "page_number": 12,
  "section_title": "Gradient Descent",
  "chunk_index": 28,
  "source_type": "pdf",
  "created_at": "2026-06-22T10:00:00Z"
}
```

---

## 14. Qdrant Collection Design

### Collection Name

```txt
documind_chunks
```

### Vector Config

Use one vector size depending on your embedding model.

Examples:

```txt
OpenAI text-embedding-3-small → 1536 dimensions
all-MiniLM-L6-v2 → 384 dimensions
bge-small-en-v1.5 → 384 dimensions
```

### Payload Fields

```json
{
  "text": "chunk text here",
  "document_id": "doc_123",
  "file_name": "networking_notes.pdf",
  "page_number": 4,
  "tags": ["networking", "ccna"],
  "source_type": "pdf",
  "uploaded_by": "user_123",
  "created_at": "2026-06-22"
}
```

### Payload Indexing

Create indexes for frequently filtered fields:

```txt
document_id
file_name
source_type
tags
uploaded_by
created_at
```

---

## 15. Retrieval Pipeline

```mermaid
flowchart TD
    A[User Question] --> B[Optional Query Rewriting]
    B --> C[Vector Search in Qdrant]
    C --> D[Metadata Filter]
    D --> E[Top-K Chunks]
    E --> F[Optional Reranking]
    F --> G[Context Builder]
    G --> H[LLM Answer]
    H --> I[Answer + Citations]
```

### Recommended Retrieval Settings

```txt
initial_top_k = 15
rerank_top_k = 5
final_context_chunks = 5
```

### Retrieval Best Practices

- Retrieve more chunks than you need.
- Rerank before sending to the LLM.
- Deduplicate similar chunks.
- Prefer chunks from different pages/sections when possible.
- Always pass source metadata to the answer generator.
- Do not allow the LLM to answer from memory when context is missing.

---

## 16. Reranking

Reranking improves answer quality significantly.

Options:

```txt
cross-encoder/ms-marco-MiniLM-L-6-v2
BAAI/bge-reranker-base
Cohere Rerank
Jina Reranker
```

Pipeline:

```txt
Retrieve top 15 from Qdrant
→ Rerank top 15
→ Keep best 5
→ Generate answer
```

---

## 17. Prompt Template

Use a strict grounded-answer prompt.

```txt
You are DocuMind, a reliable document-grounded AI assistant.

Answer the user's question using only the provided context.

Rules:
1. If the answer is not present in the context, say you could not find enough information.
2. Do not invent facts.
3. Cite the source document and page number for every important claim.
4. Keep the answer clear and practical.
5. If multiple sources disagree, mention the disagreement.

Context:
{context}

Question:
{question}

Answer:
```

---

## 18. Citation Format

Every answer should include citations like:

```txt
According to the document, gradient descent updates model parameters by moving in the direction that reduces loss.

Sources:
1. ml_notes.pdf, page 12
2. deep_learning_intro.pdf, page 47
```

For frontend citation cards, use:

```json
{
  "source_id": "chunk_123",
  "file_name": "ml_notes.pdf",
  "page_number": 12,
  "section_title": "Gradient Descent",
  "snippet": "Gradient descent is an optimization algorithm..."
}
```

---

## 19. API Endpoints

### Health

```txt
GET /health
```

Returns:

```json
{
  "status": "ok"
}
```

### Upload Document

```txt
POST /documents/upload
```

Request:

```txt
multipart/form-data
file: PDF/DOCX/TXT/MD
```

Response:

```json
{
  "document_id": "uuid",
  "status": "processing"
}
```

### List Documents

```txt
GET /documents
```

Response:

```json
[
  {
    "document_id": "uuid",
    "file_name": "ml_notes.pdf",
    "status": "ready",
    "created_at": "2026-06-22"
  }
]
```

### Ask Question

```txt
POST /chat
```

Request:

```json
{
  "question": "What is gradient descent?",
  "document_ids": ["uuid"],
  "top_k": 5
}
```

Response:

```json
{
  "answer": "Gradient descent is...",
  "sources": [
    {
      "file_name": "ml_notes.pdf",
      "page_number": 12,
      "snippet": "..."
    }
  ]
}
```

### Evaluate RAG

```txt
POST /evaluation/run
```

Request:

```json
{
  "question": "What is CBBA?",
  "expected_answer": "CBBA stands for Consensus-Based Bundle Algorithm..."
}
```

Response:

```json
{
  "faithfulness": 0.91,
  "answer_relevance": 0.86,
  "context_precision": 0.82
}
```

---

## 20. Database Tables

### documents

```txt
id
file_name
file_type
file_size
status
uploaded_by
created_at
updated_at
error_message
```

### chunks

```txt
id
document_id
chunk_index
text_preview
page_number
section_title
qdrant_point_id
created_at
```

### conversations

```txt
id
user_id
title
created_at
updated_at
```

### messages

```txt
id
conversation_id
role
content
sources_json
created_at
```

### evaluations

```txt
id
question
expected_answer
generated_answer
faithfulness
answer_relevance
context_precision
created_at
```

---

## 21. Evaluation Best Practices

Add an evaluation page. This is what separates a beginner project from an AI engineering project.

Track:

```txt
Retrieval Precision
Retrieval Recall
Faithfulness
Answer Relevance
Context Relevance
Latency
Token Usage
```

Tools:

```txt
RAGAS
DeepEval
LangSmith
Phoenix
TruLens
```

Minimum evaluation dataset:

```txt
20 hand-written questions
Expected answer
Expected source document
Expected page number
```

---

## 22. Logging Best Practices

Log important events:

```txt
Document uploaded
Parsing started
Parsing failed
Chunks created
Embeddings generated
Qdrant insert successful
Question received
Chunks retrieved
Answer generated
Evaluation completed
```

Never log:

```txt
API keys
JWT tokens
Passwords
Private user documents in full
```

Use structured logs:

```json
{
  "event": "retrieval_completed",
  "question_id": "uuid",
  "top_k": 8,
  "latency_ms": 420
}
```

---

## 23. Security Best Practices

- Never commit `.env`.
- Validate file size before upload.
- Restrict allowed file types.
- Sanitize filenames.
- Store uploaded files outside the public frontend directory.
- Add authentication before production deployment.
- Do not expose Qdrant directly to the public internet.
- Rate-limit chat endpoints.
- Add request timeout for LLM calls.
- Do not allow arbitrary URL ingestion without validation.
- Scan files if handling real users.
- Use HTTPS in production.

---

## 24. Error Handling Best Practices

Good error messages:

```txt
The document could not be processed because no readable text was found.
```

Bad error messages:

```txt
500 Internal Server Error
```

Handle these cases:

- Empty PDF
- Scanned PDF
- Unsupported file type
- File too large
- Qdrant connection failure
- LLM API failure
- Embedding model failure
- No relevant chunks found
- Timeout

---

## 25. Testing Plan

Write tests for:

```txt
Text extraction
Chunking
Metadata creation
Qdrant insertion
Retriever output
Citation formatting
API endpoints
File upload validation
Prompt behavior when context is missing
```

Example test cases:

```txt
Question answerable from context → answer with citation
Question not in context → says not enough information
Uploaded PDF with 10 pages → chunks contain page numbers
Unsupported file → rejected
```

---

## 26. Git and Branching Best Practices

Use clean commits.

```txt
main
dev
feature/document-upload
feature/qdrant-ingestion
feature/chat-retrieval
feature/citations
feature/evaluation-dashboard
```

Commit examples:

```txt
feat: add PDF upload endpoint
feat: implement Qdrant ingestion pipeline
feat: add citation-aware answer generation
fix: handle empty document extraction
docs: add architecture diagram
test: add retrieval pipeline tests
```

---

## 27. README Checklist

Your final README should contain:

- Project title
- One-line pitch
- Demo screenshots
- Architecture diagram
- Tech stack
- Features
- Setup instructions
- `.env.example` instructions
- Docker setup
- API examples
- Evaluation metrics
- Known limitations
- Future improvements

---

## 28. MVP Build Order

Build in this order:

```txt
1. FastAPI backend setup
2. Qdrant Docker setup
3. PDF upload endpoint
4. Text extraction
5. Chunking
6. Embeddings
7. Qdrant storage
8. Question endpoint
9. Retrieval
10. LLM answer generation
11. Citations
12. Basic frontend
13. Chat history
14. Reranking
15. Evaluation dashboard
```

Do not start with a fancy UI. First make the RAG pipeline reliable.

---

## 29. Production-Style Features to Add Later

```txt
User authentication
Multiple workspaces
Document collections
Hybrid search
Reranking
Web URL ingestion
GitHub repo ingestion
Admin dashboard
RAG evaluation
Usage analytics
Token tracking
Role-based access
Deployment to cloud
```

---

## 30. Common Mistakes to Avoid

- Building only a PDF chatbot.
- Not showing citations.
- Hardcoding API keys.
- Committing `.env`.
- Not using `.env.example`.
- Sending too many chunks to the LLM.
- Not preserving page numbers.
- Ignoring failed document processing.
- Using huge chunks.
- Using no overlap.
- Not testing retrieval quality.
- Making a beautiful UI before the backend works.
- Letting the LLM answer without retrieved context.

---

## 31. Definition of Done

The project is considered complete when:

- User can upload a PDF.
- Backend extracts and chunks text.
- Chunks are embedded and stored in Qdrant.
- User can ask a question.
- System retrieves relevant chunks.
- LLM answers using retrieved context only.
- Answer includes citations.
- `.env.example` exists.
- `.gitignore` protects secrets and local files.
- Docker Compose starts backend, frontend, Qdrant, PostgreSQL, and Redis.
- README explains setup clearly.
- At least 10 evaluation questions are tested.

---

## 32. Best GitHub Description

Use this as the GitHub repository description:

```txt
A production-style RAG knowledge assistant built with FastAPI, LangChain, Qdrant, and Next.js, featuring document ingestion, semantic retrieval, citations, reranking, and RAG evaluation.
```

---

## 33. Final Resume Bullet Points

Use these after building the project:

```txt
Built a production-style Retrieval-Augmented Generation system using LangChain, Qdrant, FastAPI, and Next.js for document-grounded question answering with source citations.

Implemented document ingestion, semantic chunking, vector embedding storage, metadata-aware retrieval, reranking, and grounded LLM response generation.

Added RAG evaluation workflows using faithfulness, answer relevance, and context precision metrics to measure retrieval and generation quality.

Containerized the full stack using Docker Compose with FastAPI, Qdrant, PostgreSQL, Redis, and Next.js.
```

---

## 34. Prompt for AI Coding Agent

Use this prompt with Claude Code, Cursor, or another coding agent:

```txt
Build a semi-professional production-style RAG knowledge assistant named DocuMind RAG.

Tech stack:
- Backend: FastAPI, Python, LangChain, Qdrant, PostgreSQL, Redis
- Frontend: Next.js, TypeScript, Tailwind CSS, shadcn/ui
- AI: OpenAI/Gemini/Groq/Ollama support through environment variables
- Embeddings: OpenAI embeddings or local Sentence Transformers
- Deployment: Docker Compose

Core requirements:
1. Create a clean folder structure with backend, frontend, docs, scripts, and tests.
2. Add .env.example and ensure .env is ignored.
3. Add a strong .gitignore for Python, Node, Docker, local storage, logs, and secrets.
4. Implement document upload for PDF, TXT, DOCX, and Markdown.
5. Extract text and preserve metadata such as file name, page number, section title, and chunk index.
6. Chunk documents using configurable chunk size and overlap.
7. Generate embeddings and store vectors in Qdrant with payload metadata.
8. Create a chat endpoint that retrieves relevant chunks and generates grounded answers.
9. Every answer must include citations with file name, page number, and snippet.
10. Add optional metadata filtering by document, file type, tag, and upload date.
11. Add optional reranking before answer generation.
12. Add a frontend with document upload, processing status, chat UI, and source citation cards.
13. Add an evaluation module for test questions, expected answers, retrieved chunks, faithfulness, and relevance.
14. Add Docker Compose for backend, frontend, Qdrant, PostgreSQL, and Redis.
15. Add clear README setup instructions.

Best practices:
- Never hardcode API keys.
- Use environment variables through .env.
- Commit only .env.example.
- Validate upload size and file type.
- Handle failed processing cleanly.
- Do not let the LLM answer if no relevant context is retrieved.
- Add tests for chunking, retrieval, and citations.
- Use clear commit-style file organization.
- Keep code modular and readable.
```

---

## 35. Final Advice

This project becomes strong only when you treat retrieval quality seriously.

The magic is not in calling LangChain. The magic is in:

```txt
clean ingestion
good chunks
correct metadata
strong retrieval
reranking
citations
evaluation
```

That is what makes it look like an actual AI engineering project instead of another tutorial clone.
