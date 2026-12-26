"""Server-less end-to-end smoke test: ingest a real repo and exercise every feature.

Runs the whole pipeline in one process with no external services — SQLite for
metadata, embedded Qdrant (:memory:) for vectors, local embeddings. The final
LLM generation step runs only if an OpenAI-compatible key is configured;
otherwise it prints the assembled grounded context + citations and skips the call.

Usage (from the backend/ directory, with deps installed):
    python ../scripts/e2e_smoke.py [https://github.com/owner/repo]
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Allow the documented direct script invocation without installing the backend.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

# Configure a server-less environment BEFORE importing the app (settings cache).
os.environ.setdefault("DATABASE_URL", "sqlite:///./e2e_smoke.db")
os.environ.setdefault("QDRANT_LOCATION", ":memory:")
os.environ.setdefault("EMBEDDING_PROVIDER", "local")
os.environ.setdefault("RERANK_ENABLED", "false")  # skip the extra model download
os.environ.setdefault("MAX_ISSUES", "30")
os.environ.setdefault("MAX_PRS", "30")
os.environ.setdefault("MAX_COMMITS", "30")

from app.analysis import maintenance, style, tests  # noqa: E402
from app.analysis.importance import analyze_importance  # noqa: E402
from app.analysis.issues import triage_issues  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.constants import IssueFilter, RepoStatus  # noqa: E402
from app.db.init_db import create_all  # noqa: E402
from app.db.models import Repository  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.generation.answer_builder import (  # noqa: E402
    build_context,
    get_answer_builder,
    to_citation,
)
from app.ingestion.github_client import parse_repo_url  # noqa: E402
from app.ingestion.pipeline import run_ingestion  # noqa: E402
from app.retrieval.retriever import get_retriever  # noqa: E402
from sqlalchemy import select  # noqa: E402

DEFAULT_REPO = "https://github.com/octocat/Hello-World"


def _section(title: str) -> None:
    """Print a section header."""
    print(f"\n{'=' * 70}\n{title}\n{'=' * 70}")


def _resolve_repo(url: str) -> Repository:
    """Find or create the repository row for a URL and return it."""
    owner, name = parse_repo_url(url)
    db = SessionLocal()
    try:
        repo = db.scalar(
            select(Repository).where(Repository.owner == owner, Repository.name == name)
        )
        if repo is None:
            repo = Repository(owner=owner, name=name, url=url, status=RepoStatus.QUEUED.value)
            db.add(repo)
            db.commit()
            db.refresh(repo)
        return repo
    finally:
        db.close()


def main() -> None:
    """Ingest the target repo and print the result of every feature."""
    url = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_REPO
    settings = get_settings()
    create_all()

    _section(f"INGESTING {url}")
    repo = _resolve_repo(url)
    run_ingestion(repo.id)

    db = SessionLocal()
    repo = db.get(Repository, repo.id)
    print(f"status            : {repo.status}")
    print(f"primary_language  : {repo.primary_language}")
    print(f"files / chunks    : {repo.num_files} / {repo.num_chunks}")
    print(f"stars             : {repo.stars}")
    if repo.status != RepoStatus.READY.value:
        print(f"error             : {repo.error_message}")
        sys.exit(1)

    _section("RETRIEVAL  (semantic search over the repo)")
    retriever = get_retriever(settings)
    question = "What is this project and what does it contain?"
    hits = retriever.retrieve(question, repo.id, top_k=3, rerank=False)
    for i, hit in enumerate(hits, 1):
        p = hit.payload
        loc = f"{p.get('file_path')}:{p.get('start_line')}-{p.get('end_line')}"
        print(f"[{i}] score={hit.score:.3f}  {p.get('content_type')}  {loc}")
        print(f"    {p.get('text', '')[:120].strip()!r}")

    _section("ANALYZER: maintenance")
    m = maintenance.analyze_maintenance(db, repo)
    print(f"verdict={m['verdict']}  score={m['score']}")
    for s in m["signals"]:
        print(f"  - {s}")

    _section("ANALYZER: important files")
    for f in analyze_importance(db, repo)["files"][:8]:
        print(f"  {f['importance_score']:.2f}  {f['path']}  {f['reasons']}")

    _section("ANALYZER: coding style")
    st = style.analyze_style(db, repo)
    print(f"linters={st['linters']}  formatters={st['formatters']}")
    print(f"conventions={st['conventions']}")

    _section("ANALYZER: tests")
    tr = tests.analyze_tests(db, repo)
    print(f"commands={[c['command'] for c in tr['commands']] or tr['notes']}")

    _section("ANALYZER: issue triage")
    for f in (IssueFilter.BEGINNER, IssueFilter.STALE, IssueFilter.MEANINGFUL):
        res = triage_issues(db, repo, f, limit=3)
        print(f"\n  filter={f.value}  count={res['count']}")
        for issue in res["issues"]:
            print(f"    #{issue['number']} score={issue['score']} {issue['title'][:46]!r}")
            print(f"        reasons: {issue['reasons']}")

    _section("GENERATION  (grounded answer + citations)")
    print(f"Q: {question}\n")
    print("Assembled context (truncated):")
    print(build_context(hits)[:600])
    if settings.openai_api_key and settings.openai_api_key not in {"", "your_api_key_here"}:
        answer, citations = get_answer_builder(settings).build(question, hits)
        print(f"\nANSWER:\n{answer}")
        print("\nCITATIONS:")
        for c in citations:
            print(f"  - {c.content_type.value} {c.file_path} ({c.url})")
    else:
        print("\n[LLM generation skipped — set OPENAI_API_KEY / OPENAI_BASE_URL to enable]")
        print("Citations that would back the answer:")
        for c in (to_citation(h) for h in hits):
            print(f"  - {c.content_type.value} {c.file_path}:{c.start_line}-{c.end_line}")

    db.close()
    _section("E2E SMOKE COMPLETE ✓")


if __name__ == "__main__":
    main()
