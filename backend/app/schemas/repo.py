"""DTOs for repository ingestion and status."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.core.errors import ValidationError as RepoValidationError
from app.ingestion.github_client import parse_repo_url


class IngestRequest(BaseModel):
    """Request body for kicking off ingestion of a GitHub repository."""

    url: str = Field(..., description="GitHub repository URL, e.g. https://github.com/owner/repo")
    ref: str | None = Field(default=None, description="Optional branch/tag/commit to clone.")

    @field_validator("url")
    @classmethod
    def _validate_github_url(cls, value: str) -> str:
        """Reject anything that is not a parseable GitHub repository URL (-> 422)."""
        try:
            parse_repo_url(value)
        except RepoValidationError as exc:
            # Raise ValueError so FastAPI/Pydantic returns a 422 with detail.
            raise ValueError(str(exc)) from exc
        return value


class IngestResponse(BaseModel):
    """Response returned immediately after queuing ingestion."""

    repo_id: str
    status: str


class RepoSummary(BaseModel):
    """Compact repository view for list endpoints."""

    repo_id: str
    owner: str
    name: str
    url: str
    status: str
    primary_language: str | None = None
    stars: int = 0
    num_files: int = 0
    num_chunks: int = 0
    ingested_at: datetime | None = None


class RepoDetail(RepoSummary):
    """Full repository view including counts and error state."""

    description: str | None = None
    default_branch: str = "main"
    license_name: str | None = None
    open_issues_count: int = 0
    error_message: str | None = None
    pushed_at: datetime | None = None
