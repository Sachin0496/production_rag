"""File-type knowledge: language detection and code/doc/config classification.

Centralised so the cloner (what to skip), the loader (how to classify), and the
chunker (which language splitter to use) all agree on the same rules.
"""

from __future__ import annotations

import os

from app.core.constants import ContentType

# Map file extension -> human-readable language name.
LANGUAGE_BY_EXT: dict[str, str] = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".java": "java",
    ".go": "go",
    ".rb": "ruby",
    ".rs": "rust",
    ".c": "c",
    ".h": "c",
    ".cpp": "cpp",
    ".cc": "cpp",
    ".hpp": "cpp",
    ".cs": "csharp",
    ".php": "php",
    ".kt": "kotlin",
    ".swift": "swift",
    ".scala": "scala",
    ".sh": "bash",
    ".sql": "sql",
    ".html": "html",
    ".css": "css",
    ".scss": "css",
}

# Documentation-like text files.
DOC_EXTENSIONS = {".md", ".mdx", ".rst", ".txt", ".adoc"}

# Configuration files by extension and by exact (lowercased) filename.
CONFIG_EXTENSIONS = {".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".env", ".xml"}
CONFIG_FILENAMES = {
    "dockerfile",
    "makefile",
    ".gitignore",
    ".dockerignore",
    ".editorconfig",
    "requirements.txt",
    "package.json",
    "pyproject.toml",
    "setup.cfg",
    "setup.py",
    "go.mod",
    "cargo.toml",
    "pom.xml",
    "build.gradle",
}

# Directories that are never worth indexing (vendored deps, build output, VCS).
SKIP_DIRS = {
    ".git",
    ".github",
    "node_modules",
    "dist",
    "build",
    "out",
    "target",
    "vendor",
    ".venv",
    "venv",
    "__pycache__",
    ".next",
    ".idea",
    ".vscode",
    "coverage",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
}

# Binary / non-text extensions we never try to read.
BINARY_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".svg", ".ico", ".webp", ".bmp",
    ".pdf", ".zip", ".gz", ".tar", ".tgz", ".rar", ".7z",
    ".mp3", ".mp4", ".mov", ".avi", ".wav", ".ogg",
    ".woff", ".woff2", ".ttf", ".eot", ".otf",
    ".so", ".dll", ".dylib", ".exe", ".bin", ".o", ".a", ".class", ".pyc",
    ".lock",  # lockfiles are huge and low-signal
    ".min.js", ".min.css",
}


def detect_language(path: str) -> str | None:
    """Return the programming language for a path, or None if not code."""
    _, ext = os.path.splitext(path.lower())
    return LANGUAGE_BY_EXT.get(ext)


def classify_content_type(path: str) -> ContentType:
    """Classify a file path as code, documentation, or configuration."""
    filename = os.path.basename(path).lower()
    _, ext = os.path.splitext(filename)

    if filename in CONFIG_FILENAMES or ext in CONFIG_EXTENSIONS:
        return ContentType.CONFIG
    if ext in DOC_EXTENSIONS:
        return ContentType.DOC
    if ext in LANGUAGE_BY_EXT:
        return ContentType.CODE
    # Unknown text files default to documentation rather than code.
    return ContentType.DOC


def is_binary_extension(path: str) -> bool:
    """Return True if the path's extension marks it as binary / non-text."""
    lower = path.lower()
    if lower.endswith((".min.js", ".min.css")):
        return True
    _, ext = os.path.splitext(lower)
    return ext in BINARY_EXTENSIONS
