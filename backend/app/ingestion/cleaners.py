"""Light text normalization applied before chunking.

Deliberately conservative for code: we normalise line endings and trim trailing
whitespace but never reflow or drop blank lines, because line numbers must stay
faithful for `file:line` citations.
"""

from __future__ import annotations

from app.core.constants import ContentType


def normalize_newlines(text: str) -> str:
    """Convert CRLF/CR line endings to LF."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def clean_text(text: str, content_type: ContentType) -> str:
    """Normalize text for the given content type, preserving line structure."""
    text = normalize_newlines(text)
    # Strip trailing whitespace per line without changing the line count.
    lines = [line.rstrip() for line in text.split("\n")]
    cleaned = "\n".join(lines).strip("\n")
    return cleaned


def is_meaningful(text: str, min_chars: int = 20) -> bool:
    """Return True if the cleaned text carries enough signal to index."""
    return len(text.strip()) >= min_chars
