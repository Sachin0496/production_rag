"""Shallow git clone + a filtered walk of the repository's text files."""

from __future__ import annotations

import os
import shutil
import subprocess
from collections.abc import Iterator
from dataclasses import dataclass

from app.core.config import Settings, get_settings
from app.core.constants import ContentType
from app.core.errors import RepoTooLargeError, UpstreamServiceError, ValidationError
from app.core.logging import get_logger
from app.ingestion.filetypes import classify_content_type, detect_language, is_binary_extension

logger = get_logger(__name__)


@dataclass(frozen=True)
class WalkedFile:
    """A text file selected for indexing, with its classification metadata."""

    rel_path: str  # path relative to the repo root, used in citations
    abs_path: str
    language: str | None
    content_type: ContentType
    size_bytes: int


def clone_repo(clone_url: str, dest: str, ref: str | None = None) -> str:
    """Shallow-clone `clone_url` into `dest` (optionally at `ref`); return dest."""
    if os.path.exists(dest):
        shutil.rmtree(dest)
    os.makedirs(os.path.dirname(dest), exist_ok=True)

    cmd = ["git", "clone", "--depth", "1"]
    if ref:
        cmd += ["--branch", ref]
    cmd += [clone_url, dest]

    result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    if result.returncode != 0:
        message = result.stderr.strip() or "git clone failed"
        if ref and "not found in upstream" in message:
            raise ValidationError(f"Ref '{ref}' was not found in {clone_url}.")
        raise UpstreamServiceError(f"Failed to clone repository: {message}")
    return dest


def directory_size_mb(root: str) -> float:
    """Return the total on-disk size of a directory tree in megabytes."""
    total = 0
    for dirpath, _dirnames, filenames in os.walk(root):
        for name in filenames:
            fp = os.path.join(dirpath, name)
            if not os.path.islink(fp):
                total += os.path.getsize(fp)
    return total / (1024 * 1024)


def enforce_size_limit(root: str, settings: Settings | None = None) -> None:
    """Raise RepoTooLargeError if the cloned tree exceeds the configured cap."""
    settings = settings or get_settings()
    size = directory_size_mb(root)
    if size > settings.max_repo_mb:
        raise RepoTooLargeError(
            f"Repository is {size:.0f} MB which exceeds the {settings.max_repo_mb} MB limit."
        )


def _looks_binary(abs_path: str) -> bool:
    """Sniff the first bytes for a NUL, a reliable binary-content signal."""
    try:
        with open(abs_path, "rb") as fh:
            return b"\x00" in fh.read(2048)
    except OSError:
        return True


def walk_files(root: str, settings: Settings | None = None) -> Iterator[WalkedFile]:
    """Yield indexable text files under `root`, skipping vendored/binary content."""
    settings = settings or get_settings()
    max_bytes = settings.max_file_kb * 1024

    for dirpath, dirnames, filenames in os.walk(root):
        # Prune skip-dirs in place so os.walk does not descend into them.
        from app.ingestion.filetypes import SKIP_DIRS

        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]

        for name in filenames:
            abs_path = os.path.join(dirpath, name)
            rel_path = os.path.relpath(abs_path, root)

            if is_binary_extension(name) or os.path.islink(abs_path):
                continue
            try:
                size = os.path.getsize(abs_path)
            except OSError:
                continue
            if size == 0 or size > max_bytes:
                continue
            if _looks_binary(abs_path):
                continue

            yield WalkedFile(
                rel_path=rel_path,
                abs_path=abs_path,
                language=detect_language(name),
                content_type=classify_content_type(name),
                size_bytes=size,
            )
