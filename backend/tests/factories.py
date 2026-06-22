"""Tiny helpers for building ORM rows in tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.core.constants import RepoStatus
from app.db.models import Commit, Contributor, File, Issue, Release, Repository
from sqlalchemy.orm import Session


def make_repo(db: Session, **overrides) -> Repository:
    """Create and persist a ready Repository row with sensible defaults."""
    defaults = dict(
        owner="acme",
        name="widget",
        url="https://github.com/acme/widget",
        status=RepoStatus.READY.value,
        primary_language="Python",
    )
    defaults.update(overrides)
    repo = Repository(**defaults)
    db.add(repo)
    db.commit()
    db.refresh(repo)
    return repo


def days_ago(n: int) -> datetime:
    """Return a timezone-aware timestamp `n` days in the past."""
    return datetime.now(UTC) - timedelta(days=n)


def add_issue(db: Session, repo: Repository, number: int, **overrides) -> Issue:
    """Create and persist an Issue row with defaults overridable per field."""
    defaults = dict(
        repo_id=repo.id,
        number=number,
        title=f"Issue {number}",
        body="A reasonably detailed description of the problem to be solved here.",
        state="open",
        labels=[],
        comments_count=0,
        reactions_count=0,
        url=f"https://github.com/{repo.owner}/{repo.name}/issues/{number}",
        created_at=days_ago(30),
        updated_at=days_ago(30),
    )
    defaults.update(overrides)
    issue = Issue(**defaults)
    db.add(issue)
    db.commit()
    return issue


def add_file(db: Session, repo: Repository, path: str, **overrides) -> File:
    """Create and persist a File row."""
    defaults = dict(repo_id=repo.id, path=path, content_type="code", loc=10)
    defaults.update(overrides)
    file = File(**defaults)
    db.add(file)
    db.commit()
    return file


def add_commit(db: Session, repo: Repository, sha: str, authored_at: datetime) -> Commit:
    """Create and persist a Commit row."""
    commit = Commit(repo_id=repo.id, sha=sha, message="fix: thing", authored_at=authored_at)
    db.add(commit)
    db.commit()
    return commit


def add_contributor(db: Session, repo: Repository, login: str, contributions: int) -> Contributor:
    """Create and persist a Contributor row."""
    contributor = Contributor(repo_id=repo.id, login=login, contributions=contributions)
    db.add(contributor)
    db.commit()
    return contributor


def add_release(db: Session, repo: Repository, tag: str, published_at: datetime) -> Release:
    """Create and persist a Release row."""
    release = Release(repo_id=repo.id, tag_name=tag, name=tag, published_at=published_at)
    db.add(release)
    db.commit()
    return release
