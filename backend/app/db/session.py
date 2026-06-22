"""SQLAlchemy engine/session factory plus a FastAPI-friendly session provider.

The engine is created lazily so importing this module never touches the database
driver or opens a connection — which keeps imports cheap and lets tests run
against an overridden session without the Postgres driver installed.
"""

from __future__ import annotations

from collections.abc import Generator
from functools import lru_cache

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

# Unbound factory; each session is bound to the lazily-created engine on demand.
_session_factory = sessionmaker(autoflush=False, expire_on_commit=False, future=True)


@lru_cache
def get_engine() -> Engine:
    """Create (once) and return the application database engine.

    `pool_pre_ping` quietly recycles connections dropped by Postgres/Docker,
    which matters because the worker holds long-lived sessions during ingestion.
    """
    url = get_settings().database_url
    engine = create_engine(url, pool_pre_ping=True, future=True)
    if url.startswith("sqlite"):
        _enable_sqlite_concurrency(engine)
    return engine


def _enable_sqlite_concurrency(engine: Engine) -> None:
    """Turn on WAL + a busy timeout so concurrent reads/writes don't error.

    Only relevant for the SQLite-backed local/demo mode; Postgres handles this
    natively. WAL lets readers proceed during a write, and the busy timeout
    makes a brief writer-lock wait instead of raising 'database is locked'.
    """

    @event.listens_for(engine, "connect")
    def _set_pragmas(dbapi_connection, _record):  # noqa: ANN001
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()


def SessionLocal() -> Session:  # noqa: N802 - factory callable, named like a class
    """Return a new Session bound to the application engine."""
    return _session_factory(bind=get_engine())


def get_db() -> Generator[Session, None, None]:
    """Yield a session for the request lifetime, closing it afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
