"""Helpers for turning API request options into retrieval filter values."""

from __future__ import annotations

from app.core.constants import ContentType


def content_type_values(content_types: list[ContentType] | None) -> list[str] | None:
    """Convert an optional list of ContentType enums to their string values."""
    if not content_types:
        return None
    return [ct.value for ct in content_types]
