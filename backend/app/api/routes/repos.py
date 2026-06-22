"""Repository ingestion and status endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_repo_or_404
from app.core.config import get_settings
from app.core.constants import RepoStatus
from app.core.logging import get_logger
from app.db.models import Repository
from app.ingestion.github_client import parse_repo_url
from app.schemas.repo import IngestRequest, IngestResponse, RepoDetail, RepoSummary

logger = get_logger(__name__)
router = APIRouter(prefix="/repos", tags=["repos"])


def _enqueue_ingestion(repo_id: str) -> None:
    """Dispatch ingestion via Celery, or in a background thread for local demo."""
    if get_settings().ingest_mode == "thread":
        import threading

        from app.ingestion.pipeline import run_ingestion

        threading.Thread(target=run_ingestion, args=(repo_id,), daemon=True).start()
        return

    from app.workers.tasks import ingest_repo

    ingest_repo.delay(repo_id)


@router.post("/ingest", response_model=IngestResponse, status_code=202)
def ingest_repository(payload: IngestRequest, db: Session = Depends(get_db)) -> IngestResponse:
    """Create or reset a repository and queue it for asynchronous ingestion."""
    owner, name = parse_repo_url(payload.url)

    repo = db.scalar(select(Repository).where(Repository.owner == owner, Repository.name == name))
    if repo is None:
        repo = Repository(owner=owner, name=name, url=payload.url, status=RepoStatus.QUEUED.value)
        db.add(repo)
    else:
        # Re-ingest an existing repo: the pipeline clears its old data first.
        repo.status = RepoStatus.QUEUED.value
        repo.error_message = None
    db.commit()
    db.refresh(repo)

    _enqueue_ingestion(repo.id)
    logger.info("ingest_queued", extra={"repo_id": repo.id, "repo": f"{owner}/{name}"})
    return IngestResponse(repo_id=repo.id, status=repo.status)


@router.get("", response_model=list[RepoSummary])
def list_repositories(db: Session = Depends(get_db)) -> list[RepoSummary]:
    """List all ingested repositories with their status and counts."""
    repos = db.scalars(select(Repository).order_by(Repository.created_at.desc())).all()
    return [_to_summary(r) for r in repos]


@router.get("/{repo_id}", response_model=RepoDetail)
def get_repository(repo_id: str, db: Session = Depends(get_db)) -> RepoDetail:
    """Return full detail and ingestion status for a single repository."""
    repo = get_repo_or_404(db, repo_id)
    return _to_detail(repo)


def _to_summary(repo: Repository) -> RepoSummary:
    """Map a Repository ORM row to its summary DTO."""
    return RepoSummary(
        repo_id=repo.id,
        owner=repo.owner,
        name=repo.name,
        url=repo.url,
        status=repo.status,
        primary_language=repo.primary_language,
        stars=repo.stars,
        num_files=repo.num_files,
        num_chunks=repo.num_chunks,
        ingested_at=repo.ingested_at,
    )


def _to_detail(repo: Repository) -> RepoDetail:
    """Map a Repository ORM row to its detail DTO."""
    return RepoDetail(
        **_to_summary(repo).model_dump(),
        description=repo.description,
        default_branch=repo.default_branch,
        license_name=repo.license_name,
        open_issues_count=repo.open_issues_count,
        error_message=repo.error_message,
        pushed_at=repo.pushed_at,
    )
