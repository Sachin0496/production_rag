"""Style analyzer — detect the repo's formatters, linters, and conventions.

Detection is config-driven: the presence of a tool's config file (or its section
inside pyproject.toml / package.json) is strong evidence the project uses it.
A small sample of source files is inspected for indentation/quote conventions.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analysis._fsutil import file_basenames, read_repo_file
from app.db.models import File, Repository

# Config-file name -> (category, tool). Category is "formatter" or "linter".
_CONFIG_TOOLS: dict[str, tuple[str, str]] = {
    ".prettierrc": ("formatter", "prettier"),
    ".prettierrc.json": ("formatter", "prettier"),
    ".prettierrc.yml": ("formatter", "prettier"),
    "prettier.config.js": ("formatter", "prettier"),
    ".eslintrc": ("linter", "eslint"),
    ".eslintrc.js": ("linter", "eslint"),
    ".eslintrc.json": ("linter", "eslint"),
    ".eslintrc.yml": ("linter", "eslint"),
    "eslint.config.js": ("linter", "eslint"),
    ".flake8": ("linter", "flake8"),
    "ruff.toml": ("linter", "ruff"),
    ".ruff.toml": ("linter", "ruff"),
    "mypy.ini": ("linter", "mypy"),
    ".rubocop.yml": ("linter", "rubocop"),
    "rustfmt.toml": ("formatter", "rustfmt"),
    ".editorconfig": ("formatter", "editorconfig"),
}


def analyze_style(db: Session, repo: Repository) -> dict[str, Any]:
    """Return detected formatters, linters, config files, and conventions."""
    basenames = file_basenames(db, repo.id)
    formatters: set[str] = set()
    linters: set[str] = set()
    config_files: list[str] = []

    for name, (category, tool) in _CONFIG_TOOLS.items():
        if name in basenames:
            config_files.append(basenames[name])
            (formatters if category == "formatter" else linters).add(tool)

    _detect_pyproject_tools(repo, basenames, formatters, linters, config_files)
    _detect_package_json_tools(repo, basenames, formatters, linters, config_files)

    conventions = _sample_conventions(db, repo)
    return {
        "formatters": sorted(formatters),
        "linters": sorted(linters),
        "config_files": sorted(config_files),
        "conventions": conventions,
    }


def _detect_pyproject_tools(
    repo: Repository,
    basenames: dict[str, str],
    formatters: set[str],
    linters: set[str],
    config_files: list[str],
) -> None:
    """Detect tools declared via [tool.*] sections inside pyproject.toml."""
    if "pyproject.toml" not in basenames:
        return
    content = read_repo_file(repo, basenames["pyproject.toml"])
    if not content:
        return
    config_files.append(basenames["pyproject.toml"])
    if "[tool.black]" in content:
        formatters.add("black")
    if "[tool.ruff" in content:
        linters.add("ruff")
    if "[tool.isort]" in content:
        formatters.add("isort")
    if "[tool.mypy]" in content:
        linters.add("mypy")


def _detect_package_json_tools(
    repo: Repository,
    basenames: dict[str, str],
    formatters: set[str],
    linters: set[str],
    config_files: list[str],
) -> None:
    """Detect prettier/eslint declared as dependencies in package.json."""
    if "package.json" not in basenames:
        return
    content = read_repo_file(repo, basenames["package.json"])
    if not content:
        return
    if "prettier" in content:
        formatters.add("prettier")
    if "eslint" in content:
        linters.add("eslint")


def _sample_conventions(db: Session, repo: Repository, sample_size: int = 8) -> list[str]:
    """Infer indentation and quote conventions from a sample of code files."""
    code_files = db.scalars(
        select(File)
        .where(File.repo_id == repo.id, File.content_type == "code")
        .order_by(File.importance_score.desc())
        .limit(sample_size)
    ).all()

    tab_indent = space_indent = 0
    single_quotes = double_quotes = 0
    for file in code_files:
        content = read_repo_file(repo, file.path)
        if not content:
            continue
        for line in content.splitlines():
            if line.startswith("\t"):
                tab_indent += 1
            elif line.startswith("  "):
                space_indent += 1
        single_quotes += content.count("'")
        double_quotes += content.count('"')

    conventions: list[str] = []
    if tab_indent or space_indent:
        conventions.append(
            "Indents with tabs" if tab_indent > space_indent else "Indents with spaces"
        )
    if single_quotes or double_quotes:
        conventions.append(
            "Prefers single quotes" if single_quotes > double_quotes else "Prefers double quotes"
        )
    if not conventions:
        conventions.append("No clear convention detected from the sampled files.")
    return conventions
