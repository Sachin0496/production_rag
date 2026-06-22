"""Celery application configured against Redis as broker and result backend."""

from __future__ import annotations

from celery import Celery

from app.core.config import get_settings
from app.core.logging import configure_logging

_settings = get_settings()
configure_logging("INFO")

celery = Celery(
    "documind",
    broker=_settings.redis_url,
    backend=_settings.redis_url,
    include=["app.workers.tasks"],
)

# Ingestion is long-running and CPU/IO heavy; acknowledge late so a crashed
# worker re-queues the job instead of silently dropping it.
celery.conf.update(
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_track_started=True,
    result_expires=3600,
)
