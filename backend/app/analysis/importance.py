"""Importance analyzer — which files should a newcomer read first?

Uses cheap, explainable heuristics over the file inventory (entry-point names,
project manifests, path depth, size) rather than a full call graph, and persists
the resulting score back onto the File rows so other features can reuse it.
"""

from __future__ import annotations

import os
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import File, Repository

# Conventional program entry points across common ecosystems.
_ENTRYPOINT_NAMES = {
    "main.py", "app.py", "__main__.py", "manage.py", "wsgi.py", "asgi.py",
    "index.js", "index.ts", "main.js", "main.ts", "main.go", "main.rs",
    "server.js", "server.ts", "app.js", "app.ts",
}
# Project manifests that describe the whole project.
_MANIFEST_NAMES = {
    "package.json", "pyproject.toml", "setup.py", "requirements.txt",
    "go.mod", "cargo.toml", "pom.xml", "build.gradle", "dockerfile",
}
_DOC_NAMES = {"readme.md", "readme.rst", "readme.txt", "readme"}


def analyze_importance(db: Session, repo: Repository, limit: int = 20) -> dict[str, Any]:
    """Score every file, persist the scores, and return the top `limit` files."""
    files = db.scalars(select(File).where(File.repo_id == repo.id)).all()
    max_loc = max((f.loc for f in files), default=1) or 1

    scored: list[tuple[File, float, list[str]]] = []
    for file in files:
        score, reasons = _score_file(file, max_loc)
        file.importance_score = round(score, 3)
        file.is_entrypoint = os.path.basename(file.path).lower() in _ENTRYPOINT_NAMES
        scored.append((file, score, reasons))
    db.commit()

    scored.sort(key=lambda item: item[1], reverse=True)
    top = [
        {
            "path": file.path,
            "language": file.language,
            "importance_score": round(score, 3),
            "reasons": reasons,
        }
        for file, score, reasons in scored[:limit]
        if score > 0
    ]
    return {"files": top}


def _score_file(file: File, max_loc: int) -> tuple[float, list[str]]:
    """Return an importance score and the human reasons that produced it."""
    name = os.path.basename(file.path).lower()
    depth = file.path.replace("\\", "/").count("/")
    score = 0.0
    reasons: list[str] = []

    if name in _ENTRYPOINT_NAMES:
        score += 0.4
        reasons.append("Program entry point")
    if name in _MANIFEST_NAMES:
        score += 0.3
        reasons.append("Project manifest / build config")
    if name in _DOC_NAMES:
        score += 0.35
        reasons.append("Primary documentation")
    if depth == 0:
        score += 0.15
        reasons.append("Top-level file")
    elif depth == 1:
        score += 0.05

    # Larger files (by lines) tend to carry more of the implementation.
    size_factor = min(file.loc / max_loc, 1.0) * 0.2
    if size_factor > 0.05:
        score += size_factor
        reasons.append("Substantial implementation file")

    return score, reasons
