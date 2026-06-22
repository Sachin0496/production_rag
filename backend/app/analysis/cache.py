"""Persisted memoization for analyzer results, keyed by (repo, kind)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.db.models import Analysis

logger = get_logger(__name__)


def get_or_compute(
    db: Session,
    repo_id: str,
    kind: str,
    compute: Callable[[], dict[str, Any]],
    refresh: bool = False,
) -> dict[str, Any]:
    """Return a cached analysis result, computing and storing it on a miss.

    The cache write is best-effort: if persisting fails (e.g. a concurrent
    writer holds the lock), the freshly computed result is still returned so a
    transient storage hiccup never turns a read into an error.
    """
    row = db.scalar(
        select(Analysis).where(Analysis.repo_id == repo_id, Analysis.kind == kind)
    )
    if row is not None and not refresh:
        return row.result_json

    result = compute()
    try:
        if row is None:
            db.add(Analysis(repo_id=repo_id, kind=kind, result_json=result))
        else:
            row.result_json = result
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.warning("analysis_cache_write_failed", extra={"repo_id": repo_id, "kind": kind})
    return result
