"""Qdrant vector store wrapper: collection setup, upsert, search, delete.

All chunks across all repositories live in one collection; queries are always
scoped by a `repo_id` payload filter. Payload indexes on the frequently filtered
fields keep that scoping fast.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from qdrant_client import QdrantClient
from qdrant_client.http import models as qm

from app.core.config import Settings, get_settings
from app.core.errors import UpstreamServiceError
from app.core.logging import get_logger

logger = get_logger(__name__)

# Payload fields we filter on; each gets a keyword index for fast filtering.
_INDEXED_FIELDS = ("repo_id", "content_type", "file_path")

# Embedded Qdrant (path / :memory:) locks to a single client per location, so we
# share one client process-wide; otherwise two VectorStore instances would open
# independent stores that cannot see each other's data.
_embedded_clients: dict[str, QdrantClient] = {}


def _embedded_client(location: str) -> QdrantClient:
    """Return a process-shared embedded Qdrant client for `location`."""
    if location not in _embedded_clients:
        if location == ":memory:":
            _embedded_clients[location] = QdrantClient(location=":memory:")
        else:
            _embedded_clients[location] = QdrantClient(path=location)
    return _embedded_clients[location]


@dataclass
class UpsertPoint:
    """A vector plus its payload, ready to be written to Qdrant."""

    point_id: str
    vector: list[float]
    payload: dict[str, Any]


@dataclass
class SearchHit:
    """A scored search result with its full payload."""

    point_id: str
    score: float
    payload: dict[str, Any] = field(default_factory=dict)


class VectorStore:
    """Façade over QdrantClient scoped to the configured collection."""

    def __init__(self, settings: Settings | None = None) -> None:
        """Create the Qdrant client from settings (server or embedded mode)."""
        self.settings = settings or get_settings()
        self.collection = self.settings.qdrant_collection_name
        location = self.settings.qdrant_location
        if location:
            # Embedded mode (path or :memory:) — no server required; shared
            # per-process so all VectorStore instances see the same data.
            self._client = _embedded_client(location)
        else:
            self._client = QdrantClient(
                url=self.settings.qdrant_url,
                api_key=self.settings.qdrant_api_key or None,
                timeout=30,
            )

    def ensure_collection(self) -> None:
        """Create the collection and payload indexes if they do not yet exist."""
        try:
            exists = self._client.collection_exists(self.collection)
            if not exists:
                self._client.create_collection(
                    collection_name=self.collection,
                    vectors_config=qm.VectorParams(
                        size=self.settings.embedding_dim,
                        distance=qm.Distance.COSINE,
                    ),
                )
                logger.info("qdrant_collection_created", extra={"collection": self.collection})
            # Payload indexes are a no-op in embedded mode; only create them on a server.
            if self.settings.qdrant_location:
                return
            for field_name in _INDEXED_FIELDS:
                # Idempotent: Qdrant ignores creation of an existing index.
                try:
                    self._client.create_payload_index(
                        collection_name=self.collection,
                        field_name=field_name,
                        field_schema=qm.PayloadSchemaType.KEYWORD,
                    )
                except Exception:  # noqa: BLE001 - index may already exist
                    pass
        except Exception as exc:  # noqa: BLE001
            raise UpstreamServiceError(f"Could not initialise Qdrant: {exc}") from exc

    def upsert(self, points: list[UpsertPoint]) -> None:
        """Write a batch of points to the collection."""
        if not points:
            return
        try:
            self._client.upsert(
                collection_name=self.collection,
                points=[
                    qm.PointStruct(id=p.point_id, vector=p.vector, payload=p.payload)
                    for p in points
                ],
            )
        except Exception as exc:  # noqa: BLE001
            raise UpstreamServiceError(f"Qdrant upsert failed: {exc}") from exc

    def search(
        self,
        query_vector: list[float],
        repo_id: str,
        limit: int,
        content_types: list[str] | None = None,
    ) -> list[SearchHit]:
        """Vector-search within a repo, optionally restricted by content type."""
        query_filter = self._build_filter(repo_id, content_types)
        try:
            results = self._client.query_points(
                collection_name=self.collection,
                query=query_vector,
                query_filter=query_filter,
                limit=limit,
                with_payload=True,
            ).points
        except Exception as exc:  # noqa: BLE001
            raise UpstreamServiceError(f"Qdrant search failed: {exc}") from exc
        return [
            SearchHit(point_id=str(r.id), score=r.score, payload=r.payload or {})
            for r in results
        ]

    def delete_repo(self, repo_id: str) -> None:
        """Remove every point belonging to a repository (idempotent re-ingest)."""
        try:
            self._client.delete(
                collection_name=self.collection,
                points_selector=qm.FilterSelector(filter=self._build_filter(repo_id, None)),
            )
        except Exception as exc:  # noqa: BLE001
            raise UpstreamServiceError(f"Qdrant delete failed: {exc}") from exc

    @staticmethod
    def _build_filter(
        repo_id: str, content_types: list[str] | None
    ) -> qm.Filter:
        """Build a Qdrant filter scoping results to a repo and content types."""
        must: list[qm.FieldCondition] = [
            qm.FieldCondition(key="repo_id", match=qm.MatchValue(value=repo_id))
        ]
        if content_types:
            must.append(
                qm.FieldCondition(key="content_type", match=qm.MatchAny(any=content_types))
            )
        return qm.Filter(must=must)
