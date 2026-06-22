"""Issue triage and issue-scoped edit-plan endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.analysis.issues import build_edit_plan, triage_issues
from app.api.deps import get_db, get_repo_or_404
from app.core.constants import IssueFilter, RepoStatus
from app.core.errors import ValidationError
from app.schemas.chat import Citation
from app.schemas.issues import EditPlanResponse, IssueTriageResponse, TriagedIssue

router = APIRouter(prefix="/repos/{repo_id}", tags=["issues"])


@router.get("/issues", response_model=IssueTriageResponse)
def list_triaged_issues(
    repo_id: str,
    filter: IssueFilter = Query(..., description="Triage bucket to rank issues by."),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> IssueTriageResponse:
    """Return open issues ranked for a triage bucket (beginner/stale/meaningful)."""
    repo = get_repo_or_404(db, repo_id)
    if repo.status != RepoStatus.READY.value:
        raise ValidationError(f"Repository is not ready (status: {repo.status}).")

    result = triage_issues(db, repo, filter, limit)
    return IssueTriageResponse(
        repo_id=repo.id,
        filter=result["filter"],
        count=result["count"],
        issues=[TriagedIssue(**issue) for issue in result["issues"]],
    )


@router.post("/issues/{number}/edit-plan", response_model=EditPlanResponse)
def get_edit_plan(repo_id: str, number: int, db: Session = Depends(get_db)) -> EditPlanResponse:
    """Suggest which files to edit for an issue, grounded in retrieved code."""
    repo = get_repo_or_404(db, repo_id)
    if repo.status != RepoStatus.READY.value:
        raise ValidationError(f"Repository is not ready (status: {repo.status}).")

    plan = build_edit_plan(db, repo, number)
    return EditPlanResponse(
        repo_id=repo.id,
        issue_number=plan["issue_number"],
        issue_title=plan["issue_title"],
        summary=plan["summary"],
        suggested_files=plan["suggested_files"],
        relevant_chunks=[Citation(**c) for c in plan["relevant_chunks"]],
    )
