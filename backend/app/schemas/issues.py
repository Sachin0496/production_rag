"""DTOs for issue triage and issue-scoped edit plans."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from app.schemas.chat import Citation


class TriagedIssue(BaseModel):
    """An open issue annotated with a triage score and the reasons behind it."""

    number: int
    title: str
    url: str
    labels: list[str]
    comments_count: int
    state: str
    created_at: datetime | None = None
    updated_at: datetime | None = None
    age_days: int | None = None
    score: float
    reasons: list[str]


class IssueTriageResponse(BaseModel):
    """A ranked list of issues for a chosen triage bucket."""

    repo_id: str
    filter: str
    count: int
    issues: list[TriagedIssue]


class EditPlanResponse(BaseModel):
    """Suggested files to edit for an issue, grounded in retrieved code."""

    repo_id: str
    issue_number: int
    issue_title: str
    summary: str
    suggested_files: list[str]
    relevant_chunks: list[Citation]
