"""Query-time retrieval: embed -> vector search -> dedupe -> optional rerank."""

from __future__ import annotations

from app.core.config import Settings, get_settings
from app.core.constants import ContentType
from app.core.logging import get_logger
from app.ingestion.embeddings import EmbeddingProvider, get_embeddings
from app.retrieval.filters import content_type_values
from app.retrieval.qdrant_client import SearchHit, VectorStore
from app.retrieval.reranker import Reranker, get_reranker

logger = get_logger(__name__)


class Retriever:
    """Coordinates embedding, vector search, dedupe, and reranking."""

    def __init__(
        self,
        vector_store: VectorStore,
        embeddings: EmbeddingProvider,
        reranker: Reranker,
        settings: Settings,
    ) -> None:
        """Wire the retriever to its vector store, embedder, and reranker."""
        self._store = vector_store
        self._embeddings = embeddings
        self._reranker = reranker
        self._settings = settings

    def retrieve(
        self,
        query: str,
        repo_id: str,
        content_types: list[ContentType] | None = None,
        top_k: int | None = None,
        rerank: bool | None = None,
    ) -> list[SearchHit]:
        """Return the most relevant chunks for a query within one repository."""
        final_k = top_k or self._settings.final_context_chunks
        use_rerank = self._settings.rerank_enabled if rerank is None else rerank

        query_vector = self._embeddings.embed_query(query)
        candidates = self._store.search(
            query_vector=query_vector,
            repo_id=repo_id,
            limit=self._settings.initial_top_k,
            content_types=content_type_values(content_types),
        )
        candidates = _dedupe(candidates)

        if use_rerank and candidates:
            return self._reranker.rerank(query, candidates, final_k)
        return candidates[:final_k]


def _dedupe(hits: list[SearchHit]) -> list[SearchHit]:
    """Drop near-duplicate hits sharing the same leading text, keeping order."""
    seen: set[str] = set()
    unique: list[SearchHit] = []
    for hit in hits:
        key = (hit.payload.get("text", "")[:160]).strip()
        if key and key in seen:
            continue
        seen.add(key)
        unique.append(hit)
    return unique


def get_retriever(settings: Settings | None = None) -> Retriever:
    """Build a Retriever from configured components."""
    settings = settings or get_settings()
    return Retriever(
        vector_store=VectorStore(settings),
        embeddings=get_embeddings(settings),
        reranker=get_reranker(settings),
        settings=settings,
    )
