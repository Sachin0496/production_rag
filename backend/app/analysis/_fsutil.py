"""Filesystem helpers for analyzers that need to peek at cloned file contents."""

from __future__ import annotations

import os

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import File, Repository


def file_basenames(db: Session, repo_id: str) -> dict[str, str]:
    """Return a {lowercased basename: repo-relative path} map for a repo's files."""
    rows = db.scalars(select(File.path).where(File.repo_id == repo_id)).all()
    return {os.path.basename(path).lower(): path for path in rows}


def read_repo_file(repo: Repository, rel_path: str, max_bytes: int = 200_000) -> str | None:
    """Read a repo-relative file from the clone path, if it still exists."""
    if not repo.clone_path:
        return None
    abs_path = os.path.join(repo.clone_path, rel_path)
    if not os.path.isfile(abs_path):
        return None
    try:
        with open(abs_path, encoding="utf-8") as fh:
            return fh.read(max_bytes)
    except (OSError, UnicodeDecodeError):
        return None
