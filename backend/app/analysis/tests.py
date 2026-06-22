"""Test-discovery analyzer — how do you run this repository's tests?

Infers the framework and run command from project manifests and conventional
test layout, returning every plausible command with the evidence behind it.
"""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.analysis._fsutil import file_basenames, read_repo_file
from app.db.models import File, Repository


def analyze_tests(db: Session, repo: Repository) -> dict[str, Any]:
    """Return discovered test commands and any caveats for a repository."""
    basenames = file_basenames(db, repo.id)
    commands: list[dict[str, str]] = []
    notes: list[str] = []

    _detect_python(db, repo, basenames, commands)
    _detect_node(repo, basenames, commands)
    _detect_go(basenames, commands)
    _detect_rust(basenames, commands)
    _detect_jvm(basenames, commands)

    if not commands:
        notes.append("No standard test configuration was detected.")
    return {"commands": commands, "notes": notes}


def _detect_python(
    db: Session, repo: Repository, basenames: dict[str, str], commands: list[dict[str, str]]
) -> None:
    """Detect pytest / unittest from manifests and test-file conventions."""
    pyproject = (
        read_repo_file(repo, basenames["pyproject.toml"]) if "pyproject.toml" in basenames else ""
    )
    requirements = (
        read_repo_file(repo, basenames["requirements.txt"])
        if "requirements.txt" in basenames
        else ""
    )
    haystack = f"{pyproject or ''}\n{requirements or ''}".lower()

    has_test_files = db.scalar(
        select(func.count())
        .select_from(File)
        .where(File.repo_id == repo.id, File.path.ilike("%test%.py"))
    ) or 0

    if "pytest" in haystack:
        commands.append(
            {
                "framework": "pytest",
                "command": "pytest",
                "evidence": "pytest in project dependencies",
            }
        )
    elif has_test_files:
        commands.append(
            {
                "framework": "pytest",
                "command": "pytest",
                "evidence": f"{has_test_files} Python test file(s)",
            }
        )


def _detect_node(
    repo: Repository, basenames: dict[str, str], commands: list[dict[str, str]]
) -> None:
    """Detect the test command from package.json scripts / dev dependencies."""
    if "package.json" not in basenames:
        return
    content = read_repo_file(repo, basenames["package.json"])
    if not content:
        return
    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        return
    test_script = (data.get("scripts") or {}).get("test")
    if test_script:
        framework = "jest" if "jest" in test_script else "npm"
        commands.append(
            {
                "framework": framework,
                "command": "npm test",
                "evidence": f"scripts.test = '{test_script}'",
            }
        )


def _detect_go(basenames: dict[str, str], commands: list[dict[str, str]]) -> None:
    """Detect Go's built-in test runner from go.mod."""
    if "go.mod" in basenames:
        commands.append(
            {"framework": "go", "command": "go test ./...", "evidence": "go.mod present"}
        )


def _detect_rust(basenames: dict[str, str], commands: list[dict[str, str]]) -> None:
    """Detect Cargo's test runner from cargo.toml."""
    if "cargo.toml" in basenames:
        commands.append(
            {"framework": "cargo", "command": "cargo test", "evidence": "Cargo.toml present"}
        )


def _detect_jvm(basenames: dict[str, str], commands: list[dict[str, str]]) -> None:
    """Detect Maven/Gradle test goals from their build files."""
    if "pom.xml" in basenames:
        commands.append(
            {"framework": "maven", "command": "mvn test", "evidence": "pom.xml present"}
        )
    if "build.gradle" in basenames:
        commands.append(
            {"framework": "gradle", "command": "./gradlew test", "evidence": "build.gradle present"}
        )
