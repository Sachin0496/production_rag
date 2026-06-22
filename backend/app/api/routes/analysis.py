"""Repository analysis endpoints: maintenance, important files, style, tests."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.analysis import maintenance, style, tests
from app.analysis.cache import get_or_compute
from app.analysis.importance import analyze_importance
from app.api.deps import get_db, get_repo_or_404
from app.core.constants import RepoStatus
from app.core.errors import ValidationError
from app.db.models import Repository
from app.schemas.analysis import (
    ImportantFile,
    ImportantFilesResponse,
    MaintenanceResponse,
    StyleResponse,
    TestCommand,
    TestsResponse,
)

router = APIRouter(prefix="/repos/{repo_id}", tags=["analysis"])


def _ready_repo(db: Session, repo_id: str) -> Repository:
    """Load a repository and ensure ingestion has completed."""
    repo = get_repo_or_404(db, repo_id)
    if repo.status != RepoStatus.READY.value:
        raise ValidationError(f"Repository is not ready for analysis (status: {repo.status}).")
    return repo


@router.get("/maintenance", response_model=MaintenanceResponse)
def get_maintenance(
    repo_id: str, refresh: bool = Query(False), db: Session = Depends(get_db)
) -> MaintenanceResponse:
    """Report whether the repository looks actively maintained, with signals."""
    repo = _ready_repo(db, repo_id)
    result = get_or_compute(
        db, repo.id, "maintenance", lambda: maintenance.analyze_maintenance(db, repo), refresh
    )
    return MaintenanceResponse(repo_id=repo.id, **result)


@router.get("/important-files", response_model=ImportantFilesResponse)
def get_important_files(
    repo_id: str, refresh: bool = Query(False), db: Session = Depends(get_db)
) -> ImportantFilesResponse:
    """Return the files most worth reading first to understand the project."""
    repo = _ready_repo(db, repo_id)
    result = get_or_compute(
        db, repo.id, "important_files", lambda: analyze_importance(db, repo), refresh
    )
    return ImportantFilesResponse(
        repo_id=repo.id, files=[ImportantFile(**f) for f in result["files"]]
    )


@router.get("/style", response_model=StyleResponse)
def get_style(
    repo_id: str, refresh: bool = Query(False), db: Session = Depends(get_db)
) -> StyleResponse:
    """Return the detected coding-style configuration and conventions."""
    repo = _ready_repo(db, repo_id)
    result = get_or_compute(db, repo.id, "style", lambda: style.analyze_style(db, repo), refresh)
    return StyleResponse(repo_id=repo.id, **result)


@router.get("/tests", response_model=TestsResponse)
def get_tests(
    repo_id: str, refresh: bool = Query(False), db: Session = Depends(get_db)
) -> TestsResponse:
    """Return how to run the repository's tests, inferred from its config."""
    repo = _ready_repo(db, repo_id)
    result = get_or_compute(db, repo.id, "tests", lambda: tests.analyze_tests(db, repo), refresh)
    return TestsResponse(
        repo_id=repo.id,
        commands=[TestCommand(**c) for c in result["commands"]],
        notes=result["notes"],
    )
