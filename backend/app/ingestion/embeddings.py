"""Embedding providers behind a single protocol, chosen by configuration.

`LocalEmbeddings` runs a Sentence-Transformers model in-process (no API key,
the default). `OpenAICompatibleEmbeddings` calls Azure OpenAI or an OpenAI-compatible
`/embeddings` endpoint. Both are lazily initialised so importing this module is
cheap and the heavy model only loads on first use.
"""

from __future__ import annotations

from typing import Protocol

from app.core.config import Settings, get_settings
from app.core.errors import UpstreamServiceError
from app.core.logging import get_logger

logger = get_logger(__name__)


class EmbeddingProvider(Protocol):
    """Anything that can turn text into fixed-size vectors."""

    dimension: int

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of documents/passages."""
        ...

    def embed_query(self, text: str) -> list[float]:
        """Embed a single search query."""
        ...


class LocalEmbeddings:
    """Sentence-Transformers embeddings loaded lazily on first call."""

    def __init__(self, model_name: str, dimension: int) -> None:
        """Store the model name/dimension; the model is loaded on first use."""
        self.model_name = model_name
        self.dimension = dimension
        self._model = None
        # BGE models expect a query instruction for best retrieval quality.
        self._query_prefix = (
            "Represent this sentence for searching relevant passages: "
            if "bge" in model_name.lower()
            else ""
        )

    def _ensure_model(self):
        """Load and cache the Sentence-Transformers model on first access."""
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            logger.info("loading_embedding_model", extra={"model": self.model_name})
            self._model = SentenceTransformer(self.model_name)
        return self._model

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed passages, normalising vectors for cosine similarity."""
        model = self._ensure_model()
        vectors = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return [v.tolist() for v in vectors]

    def embed_query(self, text: str) -> list[float]:
        """Embed a query (with the model's instruction prefix when applicable)."""
        model = self._ensure_model()
        vector = model.encode(
            self._query_prefix + text, normalize_embeddings=True, show_progress_bar=False
        )
        return vector.tolist()


class OpenAICompatibleEmbeddings:
    """Embeddings served by an OpenAI-compatible `/embeddings` endpoint."""

    def __init__(
        self,
        model_name: str,
        dimension: int,
        base_url: str,
        api_key: str,
        *,
        azure_api_version: str | None = None,
    ) -> None:
        """Configure the client; connection is created lazily on first call."""
        self.model_name = model_name
        self.dimension = dimension
        self._base_url = base_url
        self._api_key = api_key
        self._azure_api_version = azure_api_version
        self._client = None

    def _ensure_client(self):
        """Create and cache the OpenAI client on first access."""
        if self._client is not None:
            return self._client

        from openai import AzureOpenAI, OpenAI

        if self._azure_api_version is not None:
            self._client = AzureOpenAI(
                azure_endpoint=self._base_url,
                api_key=self._api_key,
                api_version=self._azure_api_version,
            )
        else:
            self._client = OpenAI(base_url=self._base_url, api_key=self._api_key)
        return self._client

    def _embed(self, texts: list[str]) -> list[list[float]]:
        """Call the embeddings endpoint, translating failures to typed errors."""
        client = self._ensure_client()
        try:
            response = client.embeddings.create(model=self.model_name, input=texts)
        except Exception as exc:  # noqa: BLE001 - normalise any SDK/transport error
            raise UpstreamServiceError(f"Embedding request failed: {exc}") from exc
        return [item.embedding for item in response.data]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of passages."""
        return self._embed(texts)

    def embed_query(self, text: str) -> list[float]:
        """Embed a single query string."""
        return self._embed([text])[0]


_embeddings: EmbeddingProvider | None = None


def get_embeddings(settings: Settings | None = None) -> EmbeddingProvider:
    """Return the configured embedding provider (created once per process)."""
    global _embeddings
    if _embeddings is not None:
        return _embeddings
    settings = settings or get_settings()
    if settings.embedding_provider == "azure":
        _embeddings = OpenAICompatibleEmbeddings(
            model_name=settings.azure_openai_embedding_deployment,
            dimension=settings.embedding_dim,
            base_url=settings.azure_openai_endpoint,
            api_key=settings.azure_openai_api_key.get_secret_value(),
            azure_api_version=settings.azure_openai_api_version,
        )
    elif settings.embedding_provider == "openai":
        _embeddings = OpenAICompatibleEmbeddings(
            model_name=settings.embedding_model,
            dimension=settings.embedding_dim,
            base_url=settings.embedding_base_url,
            api_key=settings.embedding_api_key,
        )
    else:
        _embeddings = LocalEmbeddings(
            model_name=settings.embedding_model, dimension=settings.embedding_dim
        )
    return _embeddings
