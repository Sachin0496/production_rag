"""DTOs for the repository analyzers (maintenance, style, files, tests)."""

from __future__ import annotations

from pydantic import BaseModel


class MaintenanceResponse(BaseModel):
    """Whether a repo looks actively maintained, with the supporting signals."""

    repo_id: str
    verdict: str  # "actively maintained" | "moderately active" | "inactive" | "unknown"
    score: float  # 0..1
    signals: list[str]
    days_since_last_commit: int | None = None
    days_since_last_release: int | None = None
    commits_last_90_days: int = 0
    open_issue_ratio: float | None = None
    contributor_count: int = 0


class ImportantFile(BaseModel):
    """A file ranked by how central it appears to be in the repository."""

    path: str
    language: str | None
    importance_score: float
    reasons: list[str]


class ImportantFilesResponse(BaseModel):
    """The top-N most important files for newcomers to read first."""

    repo_id: str
    files: list[ImportantFile]


class StyleResponse(BaseModel):
    """Detected coding-style configuration and sampled conventions."""

    repo_id: str
    formatters: list[str]
    linters: list[str]
    config_files: list[str]
    conventions: list[str]


class TestCommand(BaseModel):
    """A discovered way to run a project's tests."""

    framework: str
    command: str
    evidence: str  # the config file / signal it was inferred from


class TestsResponse(BaseModel):
    """How to run the repository's tests, inferred from its config."""

    repo_id: str
    commands: list[TestCommand]
    notes: list[str]
