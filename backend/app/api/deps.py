"""FastAPI dependency providers and small shared lookups."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.db.models import Repository
from app.db.session import get_db  # re-exported for route handlers

__all__ = ["get_db", "get_repo_or_404"]


def get_repo_or_404(db: Session, repo_id: str) -> Repository:
    """Return a repository by id or raise NotFoundError."""
    repo = db.get(Repository, repo_id)
    if repo is None:
        raise NotFoundError(f"No repository with id '{repo_id}'.")
    return repo
