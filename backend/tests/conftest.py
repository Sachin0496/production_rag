"""Shared test fixtures: an in-memory database and a dependency-overridden app."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from app.core.config import Settings
from app.db.models import Base
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool


@pytest.fixture
def settings() -> Settings:
    """Return test settings with small chunk sizes for fast, predictable splits."""
    return Settings(chunk_size=200, chunk_overlap=20, rerank_enabled=False)


@pytest.fixture
def engine() -> Engine:
    """Create a shared in-memory SQLite engine with the full schema."""
    eng = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(eng)
    return eng


@pytest.fixture
def db_session(engine: Engine) -> Iterator[Session]:
    """Yield a SQLAlchemy session bound to the in-memory engine."""
    session = sessionmaker(bind=engine)()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(db_session: Session):
    """Return a TestClient whose `get_db` dependency uses the in-memory session.

    The app is instantiated without its lifespan (plain TestClient), so no real
    Postgres/Qdrant connection is attempted during tests.
    """
    from app.api.deps import get_db
    from app.main import app
    from fastapi.testclient import TestClient

    def _override_get_db() -> Iterator[Session]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()
