"""Maintenance analyzer — is this repository actively maintained?

Combines several independent signals (recency of commits, commit volume, release
cadence, open/closed issue balance, contributor breadth) into a 0..1 score and a
plain-language verdict, plus the signals themselves so the answer is explainable.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.analysis.timeutils import as_utc, days_since
from app.db.models import Commit, Contributor, Issue, Release, Repository


def analyze_maintenance(db: Session, repo: Repository) -> dict[str, Any]:
    """Compute maintenance signals, a 0..1 score, and a verdict for a repo."""
    now = datetime.now(UTC)

    last_commit = _latest(db, Commit, Commit.authored_at, repo.id) or as_utc(repo.pushed_at)
    last_release = _latest(db, Release, Release.published_at, repo.id)
    days_commit = days_since(last_commit, now)
    days_release = days_since(last_release, now)

    commits_90 = _commits_since(db, repo.id, now - timedelta(days=90))
    open_ratio = _open_issue_ratio(db, repo.id)
    contributor_count = db.scalar(
        select(func.count()).select_from(Contributor).where(Contributor.repo_id == repo.id)
    ) or 0

    signals: list[str] = []
    score = 0.0

    # Recency of the last commit is the strongest single signal.
    if days_commit is None:
        signals.append("No commit history available.")
    elif days_commit <= 30:
        score += 0.4
        signals.append(f"Last commit was {days_commit} days ago.")
    elif days_commit <= 180:
        score += 0.2
        signals.append(f"Last commit was {days_commit} days ago.")
    else:
        signals.append(f"Last commit was {days_commit} days ago (stale).")

    if commits_90 >= 20:
        score += 0.25
        signals.append(f"{commits_90} commits in the last 90 days.")
    elif commits_90 > 0:
        score += 0.1
        signals.append(f"{commits_90} commits in the last 90 days.")
    else:
        signals.append("No commits in the last 90 days.")

    if days_release is not None and days_release <= 180:
        score += 0.15
        signals.append(f"Released {days_release} days ago.")
    elif days_release is not None:
        signals.append(f"Last release was {days_release} days ago.")

    if contributor_count >= 5:
        score += 0.1
        signals.append(f"{contributor_count} contributors.")
    elif contributor_count > 0:
        signals.append(f"{contributor_count} contributor(s).")

    if open_ratio is not None:
        if open_ratio <= 0.5:
            score += 0.1
            signals.append(f"{open_ratio:.0%} of issues are still open.")
        else:
            signals.append(f"{open_ratio:.0%} of issues are still open (high backlog).")

    score = round(min(score, 1.0), 2)
    return {
        "verdict": _verdict(score, days_commit),
        "score": score,
        "signals": signals,
        "days_since_last_commit": days_commit,
        "days_since_last_release": days_release,
        "commits_last_90_days": commits_90,
        "open_issue_ratio": round(open_ratio, 2) if open_ratio is not None else None,
        "contributor_count": contributor_count,
    }


def _verdict(score: float, days_commit: int | None) -> str:
    """Translate the numeric score into a plain-language verdict."""
    if days_commit is None:
        return "unknown"
    if score >= 0.7:
        return "actively maintained"
    if score >= 0.4:
        return "moderately active"
    return "inactive"


def _latest(db: Session, model, column, repo_id: str):
    """Return the most recent value of a timestamp column for a repository."""
    return db.scalar(select(func.max(column)).where(model.repo_id == repo_id))


def _commits_since(db: Session, repo_id: str, since: datetime) -> int:
    """Count commits authored on or after `since` for a repository."""
    return db.scalar(
        select(func.count())
        .select_from(Commit)
        .where(Commit.repo_id == repo_id, Commit.authored_at >= since)
    ) or 0


def _open_issue_ratio(db: Session, repo_id: str) -> float | None:
    """Return the fraction of a repo's issues that are still open, or None."""
    total = db.scalar(
        select(func.count()).select_from(Issue).where(Issue.repo_id == repo_id)
    ) or 0
    if total == 0:
        return None
    open_count = db.scalar(
        select(func.count())
        .select_from(Issue)
        .where(Issue.repo_id == repo_id, Issue.state == "open")
    ) or 0
    return open_count / total
