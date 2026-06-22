"""FastAPI application: lifespan setup, exception mapping, and router mounting."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import analysis, chat, health, issues, repos
from app.core.config import get_settings
from app.core.errors import DocuMindError
from app.core.logging import configure_logging, get_logger
from app.db.init_db import create_all
from app.retrieval.qdrant_client import VectorStore

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialise logging, database tables, and the Qdrant collection on boot."""
    settings = get_settings()
    configure_logging("DEBUG" if settings.debug else "INFO")
    # Zero-config dev: ensure schema + vector collection exist. Failures here are
    # logged but non-fatal so the API can still report health while a dependency
    # (Postgres/Qdrant) is still starting up.
    try:
        create_all()
    except Exception:  # noqa: BLE001
        logger.exception("db_init_failed")
    try:
        VectorStore(settings).ensure_collection()
    except Exception:  # noqa: BLE001
        logger.exception("qdrant_init_failed")
    logger.info("startup_complete", extra={"app": settings.app_name})
    yield


def create_app() -> FastAPI:
    """Build and configure the FastAPI application instance."""
    settings = get_settings()
    app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(DocuMindError)
    async def _handle_documind_error(_: Request, exc: DocuMindError) -> JSONResponse:
        """Translate typed application errors into clean JSON responses."""
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})

    for module in (health, repos, chat, issues, analysis):
        app.include_router(module.router)

    return app


app = create_app()
