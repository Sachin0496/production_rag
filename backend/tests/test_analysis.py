"""Tests for the analyzers: maintenance, issue triage, importance, style, tests."""

from __future__ import annotations

from app.analysis import maintenance, style, tests
from app.analysis.importance import analyze_importance
from app.analysis.issues import triage_issues
from app.core.constants import IssueFilter

from tests.factories import (
    add_commit,
    add_contributor,
    add_file,
    add_issue,
    add_release,
    days_ago,
    make_repo,
)


def test_maintenance_active_repo(db_session) -> None:
    """A repo with recent commits, a release, and contributors reads as active."""
    repo = make_repo(db_session, pushed_at=days_ago(3))
    for i in range(25):
        add_commit(db_session, repo, sha=f"sha{i}", authored_at=days_ago(i + 1))
    add_release(db_session, repo, tag="v1.2.0", published_at=days_ago(20))
    for i in range(5):
        add_contributor(db_session, repo, login=f"dev{i}", contributions=10)
    add_issue(db_session, repo, 1, state="closed")
    add_issue(db_session, repo, 2, state="open")

    result = maintenance.analyze_maintenance(db_session, repo)
    assert result["verdict"] == "actively maintained"
    assert result["score"] >= 0.7
    assert result["commits_last_90_days"] >= 20


def test_maintenance_inactive_repo(db_session) -> None:
    """A repo whose last commit is years old reads as inactive."""
    repo = make_repo(db_session, pushed_at=days_ago(900))
    add_commit(db_session, repo, sha="old", authored_at=days_ago(900))

    result = maintenance.analyze_maintenance(db_session, repo)
    assert result["verdict"] == "inactive"


def test_triage_beginner_bucket(db_session) -> None:
    """Good-first-issue labeled issues surface in the beginner bucket."""
    repo = make_repo(db_session)
    add_issue(db_session, repo, 1, labels=["good first issue"], is_good_first_issue=True)
    add_issue(db_session, repo, 2, labels=["bug"], reactions_count=5)

    result = triage_issues(db_session, repo, IssueFilter.BEGINNER)
    numbers = [issue["number"] for issue in result["issues"]]
    assert 1 in numbers
    assert result["issues"][0]["number"] == 1  # highest score first


def test_triage_stale_bucket(db_session) -> None:
    """Old, quiet, detailed, non-blocked issues surface as stale-but-solvable."""
    repo = make_repo(db_session)
    add_issue(db_session, repo, 1, updated_at=days_ago(300), created_at=days_ago(400))
    add_issue(db_session, repo, 2, updated_at=days_ago(2), created_at=days_ago(2))

    result = triage_issues(db_session, repo, IssueFilter.STALE)
    numbers = [issue["number"] for issue in result["issues"]]
    assert 1 in numbers
    assert 2 not in numbers  # too recent to be stale


def test_triage_meaningful_bucket(db_session) -> None:
    """Bug-labeled issues with engagement surface in the meaningful bucket."""
    repo = make_repo(db_session)
    add_issue(db_session, repo, 1, labels=["bug"], reactions_count=8, comments_count=4)

    result = triage_issues(db_session, repo, IssueFilter.MEANINGFUL)
    assert result["count"] == 1
    assert "Confirmed bug" in result["issues"][0]["reasons"]


def test_importance_ranks_entrypoints_and_docs(db_session) -> None:
    """Entry points, manifests, and docs rank above ordinary deep files."""
    repo = make_repo(db_session)
    add_file(db_session, repo, "main.py", loc=120)
    add_file(db_session, repo, "README.md", content_type="doc", loc=50)
    add_file(db_session, repo, "src/internal/helpers/util.py", loc=15)

    result = analyze_importance(db_session, repo)
    top_paths = [f["path"] for f in result["files"]]
    assert "main.py" in top_paths
    assert "README.md" in top_paths
    # The entry point outranks the documentation, and an ordinary deep file with
    # no distinguishing signal scores zero and is excluded entirely.
    assert top_paths.index("main.py") < top_paths.index("README.md")
    assert "src/internal/helpers/util.py" not in top_paths


def test_style_detects_config_files(db_session) -> None:
    """Presence of tool config files implies the corresponding linters."""
    repo = make_repo(db_session)
    add_file(db_session, repo, ".eslintrc.json", content_type="config")
    add_file(db_session, repo, "ruff.toml", content_type="config")

    result = style.analyze_style(db_session, repo)
    assert "eslint" in result["linters"]
    assert "ruff" in result["linters"]


def test_tests_detects_go(db_session) -> None:
    """A go.mod yields the canonical `go test ./...` command."""
    repo = make_repo(db_session)
    add_file(db_session, repo, "go.mod", content_type="config")

    result = tests.analyze_tests(db_session, repo)
    commands = [c["command"] for c in result["commands"]]
    assert "go test ./..." in commands
