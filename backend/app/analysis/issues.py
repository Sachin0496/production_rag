"""Issue analyzer — triage open issues and build issue-scoped edit plans.

Triage sorts open issues into three actionable buckets (beginner-friendly,
stale-but-solvable, meaningful-PR) using explainable label/age/engagement
heuristics. The edit plan grounds "what files do I edit for issue #N?" in code
retrieved for that issue.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analysis.timeutils import days_since
from app.core.constants import ContentType, IssueFilter
from app.core.errors import NotFoundError
from app.core.logging import get_logger
from app.db.models import Issue, Repository
from app.generation.answer_builder import build_context, to_citation
from app.generation.llm import get_llm
from app.retrieval.retriever import get_retriever

logger = get_logger(__name__)

# Labels that disqualify an issue from the "solvable" buckets.
_BLOCKING_LABELS = {"question", "discussion", "wontfix", "invalid", "duplicate", "blocked", "stale"}
_DOC_LABELS = {"documentation", "docs"}
_BUG_LABELS = {"bug", "defect"}
_FEATURE_LABELS = {"enhancement", "feature", "feature request"}


def triage_issues(
    db: Session, repo: Repository, issue_filter: IssueFilter, limit: int = 20
) -> dict[str, Any]:
    """Return open issues scored and ranked for the requested triage bucket."""
    now = datetime.now(UTC)
    open_issues = db.scalars(
        select(Issue).where(Issue.repo_id == repo.id, Issue.state == "open")
    ).all()

    scorer = {
        IssueFilter.BEGINNER: _score_beginner,
        IssueFilter.STALE: _score_stale,
        IssueFilter.MEANINGFUL: _score_meaningful,
    }[issue_filter]

    triaged: list[dict[str, Any]] = []
    for issue in open_issues:
        score, reasons = scorer(issue, now)
        if score <= 0:
            continue
        triaged.append(_serialize(issue, score, reasons, now))

    triaged.sort(key=lambda item: item["score"], reverse=True)
    triaged = triaged[:limit]
    return {"filter": issue_filter.value, "count": len(triaged), "issues": triaged}


def build_edit_plan(db: Session, repo: Repository, issue_number: int) -> dict[str, Any]:
    """Suggest which files to edit for an issue, grounded in retrieved code."""
    issue = db.scalar(
        select(Issue).where(Issue.repo_id == repo.id, Issue.number == issue_number)
    )
    if issue is None:
        raise NotFoundError(f"Issue #{issue_number} was not found for this repository.")

    query = _join(issue.title, issue.body)
    hits = get_retriever().retrieve(
        query=query,
        repo_id=repo.id,
        content_types=[ContentType.CODE, ContentType.CONFIG],
        top_k=8,
    )

    suggested_files: list[str] = []
    for hit in hits:
        path = hit.payload.get("file_path")
        if path and path not in suggested_files:
            suggested_files.append(path)

    summary = _summarize_edit_plan(issue, hits)
    return {
        "issue_number": issue.number,
        "issue_title": issue.title,
        "summary": summary,
        "suggested_files": suggested_files,
        "relevant_chunks": [to_citation(hit).model_dump(mode="json") for hit in hits],
    }


def _summarize_edit_plan(issue: Issue, hits) -> str:
    """Generate a grounded rationale for the suggested edits, or a fallback."""
    if not hits:
        return (
            "No clearly related code was found for this issue. It may require new files "
            "or more context than the repository currently exposes."
        )
    system = (
        "You are helping a contributor plan a fix. Using ONLY the provided code excerpts, "
        "explain which files likely need changes for the issue and why. Cite excerpts with [n]. "
        "If the excerpts are insufficient, say so."
    )
    user = (
        f"Issue #{issue.number}: {issue.title}\n\n{issue.body or ''}\n\n"
        f"Code excerpts:\n{build_context(hits)}\n\nEdit plan:"
    )
    return get_llm().complete(system, user)


# --------------------------------------------------------------------------- #
# Scoring
# --------------------------------------------------------------------------- #
def _score_beginner(issue: Issue, now: datetime) -> tuple[float, list[str]]:
    """Score how approachable an issue is for a first-time contributor."""
    labels = _lower_labels(issue)
    score, reasons = 0.0, []

    if issue.is_good_first_issue:
        score += 0.6
        reasons.append("Labeled good first issue / help wanted")
    if labels & _DOC_LABELS:
        score += 0.2
        reasons.append("Documentation change")
    if issue.body and len(issue.body) < 1200:
        score += 0.1
        reasons.append("Small, well-scoped description")
    if issue.comments_count <= 3:
        score += 0.1
        reasons.append("Limited prior discussion")
    return score, reasons


def _score_stale(issue: Issue, now: datetime) -> tuple[float, list[str]]:
    """Score an open issue as stale-but-still-solvable."""
    labels = _lower_labels(issue)
    if labels & {"wontfix", "invalid", "duplicate"}:
        return 0.0, []

    updated_days = days_since(issue.updated_at, now) or 0
    if updated_days < 90:
        return 0.0, []  # not actually stale yet

    score, reasons = 0.0, []
    if updated_days >= 180:
        score += 0.4
        reasons.append(f"No activity for {updated_days} days")
    else:
        score += 0.2
        reasons.append(f"Quiet for {updated_days} days")
    if issue.comments_count <= 3:
        score += 0.2
        reasons.append("Little discussion to untangle")
    if issue.body and len(issue.body) >= 80:
        score += 0.2
        reasons.append("Has a detailed description to work from")
    if not labels & _BLOCKING_LABELS:
        score += 0.2
        reasons.append("Actionable (not a question or blocked)")
    return score, reasons


def _score_meaningful(issue: Issue, now: datetime) -> tuple[float, list[str]]:
    """Score an open issue as a candidate for a meaningful pull request."""
    labels = _lower_labels(issue)
    if labels & {"wontfix", "invalid", "duplicate"}:
        return 0.0, []

    score, reasons = 0.0, []
    if labels & _BUG_LABELS:
        score += 0.3
        reasons.append("Confirmed bug")
    if labels & _FEATURE_LABELS:
        score += 0.2
        reasons.append("Requested feature / enhancement")
    if issue.reactions_count >= 3:
        score += 0.2
        reasons.append(f"{issue.reactions_count} reactions (community interest)")
    if 1 <= issue.comments_count <= 15:
        score += 0.2
        reasons.append("Active but tractable discussion")
    if issue.body and len(issue.body) >= 80:
        score += 0.1
        reasons.append("Clear problem statement")
    return score, reasons


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _serialize(issue: Issue, score: float, reasons: list[str], now: datetime) -> dict[str, Any]:
    """Build the JSON-serializable triaged-issue record."""
    return {
        "number": issue.number,
        "title": issue.title,
        "url": issue.url,
        "labels": issue.labels or [],
        "comments_count": issue.comments_count,
        "state": issue.state,
        "created_at": issue.created_at.isoformat() if issue.created_at else None,
        "updated_at": issue.updated_at.isoformat() if issue.updated_at else None,
        "age_days": days_since(issue.created_at, now),
        "score": round(score, 2),
        "reasons": reasons,
    }


def _lower_labels(issue: Issue) -> set[str]:
    """Return the issue's labels lowercased as a set."""
    return {label.lower() for label in (issue.labels or [])}


def _join(title: str | None, body: str | None) -> str:
    """Join a title and body into a single retrieval query string."""
    return "\n\n".join(p for p in (title, body) if p).strip()
