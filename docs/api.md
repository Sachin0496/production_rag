# API Reference

Base URL: `http://localhost:8000`. Interactive docs at `/docs`.

All errors return `{"detail": "<human-readable message>"}` with an appropriate
status code (typed in `app/core/errors.py`).

---

## `GET /health`

```json
{ "status": "ok" }
```

---

## `POST /repos/ingest`

Queue a repository for asynchronous ingestion. Re-posting an existing repo
re-ingests it (old data is cleared first).

**Request**
```json
{ "url": "https://github.com/owner/repo", "ref": null }
```

**Response** `202 Accepted`
```json
{ "repo_id": "f1c2…", "status": "queued" }
```

---

## `GET /repos` · `GET /repos/{repo_id}`

List repositories, or fetch one with full detail and ingestion status
(`queued → cloning → indexing → ready` / `failed` with `error_message`).

```json
{
  "repo_id": "f1c2…",
  "owner": "owner", "name": "repo",
  "status": "ready",
  "primary_language": "Python",
  "stars": 1234,
  "num_files": 312, "num_chunks": 4810,
  "ingested_at": "2026-06-22T10:00:00Z"
}
```

---

## `POST /chat`

Grounded question answering over one repository (must be `ready`).

**Request**
```json
{
  "repo_id": "f1c2…",
  "question": "Where is authentication handled?",
  "content_types": ["code", "doc"],   // optional filter
  "top_k": 5,                          // optional
  "rerank": true,                      // optional
  "conversation_id": null              // optional, to continue a thread
}
```

**Response**
```json
{
  "answer": "Authentication is handled in app/auth/session.py [1] …",
  "grounded": true,
  "conversation_id": "a9b8…",
  "sources": [
    {
      "content_type": "code",
      "file_path": "app/auth/session.py",
      "start_line": 42, "end_line": 88,
      "url": null,
      "snippet": "def authenticate(...):",
      "score": 0.83
    }
  ]
}
```

When nothing relevant is found, `grounded` is `false`, `sources` is empty, and
`answer` is an honest "not enough information" message.

---

## `GET /repos/{repo_id}/issues?filter=`

Triage open issues. `filter` ∈ `beginner | stale | meaningful`. Optional `limit`.

```json
{
  "repo_id": "f1c2…",
  "filter": "beginner",
  "count": 7,
  "issues": [
    {
      "number": 412,
      "title": "Docs: clarify install steps",
      "url": "https://github.com/owner/repo/issues/412",
      "labels": ["good first issue", "documentation"],
      "comments_count": 1,
      "state": "open",
      "age_days": 12,
      "score": 0.9,
      "reasons": ["Labeled good first issue / help wanted", "Documentation change"]
    }
  ]
}
```

---

## `POST /repos/{repo_id}/issues/{number}/edit-plan`

Suggest which files to edit for an issue, grounded in retrieved code.

```json
{
  "repo_id": "f1c2…",
  "issue_number": 123,
  "issue_title": "Crash when token is empty",
  "summary": "The empty-token case is not handled in auth/session.py [1] …",
  "suggested_files": ["app/auth/session.py", "app/auth/tokens.py"],
  "relevant_chunks": [ /* Citation objects */ ]
}
```

---

## `GET /repos/{repo_id}/maintenance`

```json
{
  "repo_id": "f1c2…",
  "verdict": "actively maintained",
  "score": 0.85,
  "signals": ["Last commit was 3 days ago.", "27 commits in the last 90 days.", "8 contributors."],
  "days_since_last_commit": 3,
  "days_since_last_release": 20,
  "commits_last_90_days": 27,
  "open_issue_ratio": 0.34,
  "contributor_count": 8
}
```

## `GET /repos/{repo_id}/important-files`

```json
{
  "repo_id": "f1c2…",
  "files": [
    { "path": "app/main.py", "language": "python", "importance_score": 0.78,
      "reasons": ["Program entry point", "Top-level file"] }
  ]
}
```

## `GET /repos/{repo_id}/style`

```json
{
  "repo_id": "f1c2…",
  "formatters": ["black", "prettier"],
  "linters": ["ruff", "eslint", "mypy"],
  "config_files": ["pyproject.toml", ".eslintrc.json"],
  "conventions": ["Indents with spaces", "Prefers double quotes"]
}
```

## `GET /repos/{repo_id}/tests`

```json
{
  "repo_id": "f1c2…",
  "commands": [
    { "framework": "pytest", "command": "pytest", "evidence": "pytest in project dependencies" }
  ],
  "notes": []
}
```

> Analyzer results are cached per `(repo, kind)`. Pass `?refresh=true` to recompute.
