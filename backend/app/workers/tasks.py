"""Celery tasks. Thin wrappers that delegate to the ingestion pipeline."""

from __future__ import annotations

from app.core.logging import get_logger
from app.ingestion.pipeline import run_ingestion
from app.workers.celery_app import celery

logger = get_logger(__name__)


@celery.task(name="ingest_repo")
def ingest_repo(repo_id: str) -> str:
    """Run ingestion for a repository and return its id (for result tracking)."""
    logger.info("ingest_task_started", extra={"repo_id": repo_id})
    run_ingestion(repo_id)
    return repo_id
