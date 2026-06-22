"""Idempotent table creation for zero-config local development and tests.

Production schema changes should go through Alembic migrations; this helper
exists so `docker compose up` and the test suite work without a migration step.
"""

from __future__ import annotations

from sqlalchemy.engine import Engine

from app.db.models import Base
from app.db.session import get_engine


def create_all(target: Engine | None = None) -> None:
    """Create any missing tables defined on the ORM metadata."""
    Base.metadata.create_all(bind=target or get_engine())
