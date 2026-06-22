"""Small datetime helpers shared by the analyzers."""

from __future__ import annotations

from datetime import UTC, datetime


def as_utc(value: datetime | None) -> datetime | None:
    """Return a timezone-aware UTC datetime, assuming UTC for naive inputs."""
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def days_since(value: datetime | None, now: datetime | None = None) -> int | None:
    """Return whole days between `value` and now (None if value is None)."""
    value = as_utc(value)
    if value is None:
        return None
    reference = now or datetime.now(UTC)
    return max(0, (reference - value).days)
