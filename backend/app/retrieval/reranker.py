"""Cross-encoder reranker that reorders candidate chunks by query relevance.

A bi-encoder vector search is fast but approximate; rescoring the top candidates
with a cross-encoder (which sees query and passage together) materially improves
which chunks reach the LLM. The model is loaded lazily and only when enabled.
"""

from __future__ import annotations

from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.retrieval.qdrant_client import SearchHit

logger = get_logger(__name__)


class Reranker:
    """Lazily-loaded cross-encoder used to reorder retrieval candidates."""

    def __init__(self, model_name: str) -> None:
        """Store the model name; the model itself loads on first rerank."""
        self.model_name = model_name
        self._model = None

    def _ensure_model(self):
        """Load and cache the cross-encoder on first use."""
        if self._model is None:
            from sentence_transformers import CrossEncoder

            logger.info("loading_reranker", extra={"model": self.model_name})
            self._model = CrossEncoder(self.model_name)
        return self._model

    def rerank(self, query: str, hits: list[SearchHit], top_k: int) -> list[SearchHit]:
        """Return the `top_k` hits reordered by cross-encoder relevance score."""
        if not hits:
            return []
        model = self._ensure_model()
        pairs = [(query, hit.payload.get("text", "")) for hit in hits]
        scores = model.predict(pairs)
        ranked = sorted(
            zip(hits, scores, strict=True), key=lambda pair: pair[1], reverse=True
        )
        out: list[SearchHit] = []
        for hit, score in ranked[:top_k]:
            out.append(SearchHit(point_id=hit.point_id, score=float(score), payload=hit.payload))
        return out


_reranker: Reranker | None = None


def get_reranker(settings: Settings | None = None) -> Reranker:
    """Return a process-wide reranker instance."""
    global _reranker
    settings = settings or get_settings()
    if _reranker is None:
        _reranker = Reranker(settings.rerank_model)
    return _reranker
