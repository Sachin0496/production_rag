"""Read text content from cloned files, tolerating odd encodings."""

from __future__ import annotations

from app.core.logging import get_logger
from app.ingestion.git_clone import WalkedFile

logger = get_logger(__name__)


def read_text(walked: WalkedFile) -> str | None:
    """Read a file as UTF-8 (falling back to latin-1); None if unreadable."""
    try:
        with open(walked.abs_path, encoding="utf-8") as fh:
            return fh.read()
    except UnicodeDecodeError:
        try:
            with open(walked.abs_path, encoding="latin-1") as fh:
                return fh.read()
        except OSError:
            return None
    except OSError:
        logger.warning("file_unreadable", extra={"path": walked.rel_path})
        return None
