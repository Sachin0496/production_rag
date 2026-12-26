"""Ingest a repository synchronously, bypassing Celery (handy for local runs).

Usage (from the backend/ directory):
    python ../scripts/reingest.py https://github.com/owner/repo
    python ../scripts/reingest.py <existing-repo-id>
"""

from __future__ import annotations

import sys
from pathlib import Path

# Allow the documented direct script invocation without installing the backend.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.core.constants import RepoStatus
from app.db.init_db import create_all
from app.db.models import Repository
from app.db.session import SessionLocal
from app.ingestion.github_client import parse_repo_url
from app.ingestion.pipeline import run_ingestion
from sqlalchemy import select


def _resolve_repo_id(argument: str) -> str:
    """Return a repo id for either an existing id or a GitHub URL (creating it)."""
    db = SessionLocal()
    try:
        if db.get(Repository, argument) is not None:
            return argument
        owner, name = parse_repo_url(argument)
        repo = db.scalar(
            select(Repository).where(Repository.owner == owner, Repository.name == name)
        )
        if repo is None:
            repo = Repository(
                owner=owner, name=name, url=argument, status=RepoStatus.QUEUED.value
            )
            db.add(repo)
            db.commit()
            db.refresh(repo)
        return repo.id
    finally:
        db.close()


def main() -> None:
    """Parse the CLI argument, resolve the repo, and run ingestion inline."""
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(1)
    create_all()
    repo_id = _resolve_repo_id(sys.argv[1])
    print(f"Ingesting repo {repo_id} ...")
    run_ingestion(repo_id)
    print("Ingestion finished. Check the repo status via GET /repos/{id}.")


if __name__ == "__main__":
    main()
