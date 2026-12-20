"""Application settings, loaded once from the environment / `.env`."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal, Self
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LLMProvider = Literal["openai", "groq", "ollama", "custom", "azure"]
EmbeddingProvider = Literal["local", "openai", "azure"]


class Settings(BaseSettings):
    """Strongly-typed application settings for the API and ingestion worker."""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", hide_input_in_errors=True
    )

    # --- Application ---
    app_name: str = "DocuMind RAG"
    app_env: str = "development"
    debug: bool = True
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    # --- LLM (OpenAI-compatible) ---
    llm_provider: LLMProvider = "openai"
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"
    llm_timeout_seconds: float = 60.0
    llm_max_tokens: int = 1024
    llm_temperature: float = 0.1

    # --- Azure OpenAI (chat and embeddings can be selected independently) ---
    azure_openai_endpoint: str = ""
    azure_openai_api_key: SecretStr = SecretStr("")
    azure_openai_api_version: str = ""
    azure_openai_chat_deployment: str = ""
    azure_openai_embedding_deployment: str = ""

    # --- Embeddings ---
    embedding_provider: EmbeddingProvider = "local"
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_dim: int = 384
    # Optional overrides when embeddings live behind a different endpoint than
    # the chat model; otherwise the OPENAI_* values above are reused.
    openai_embedding_base_url: str = ""
    openai_embedding_api_key: str = ""

    # --- Reranker ---
    rerank_enabled: bool = True
    rerank_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"

    # --- Qdrant ---
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: str = ""
    qdrant_collection_name: str = "documind_chunks"
    # Embedded mode for local dev/tests without a Qdrant server: set to a
    # directory path for on-disk storage, or ":memory:" for an ephemeral store.
    # When set, it takes precedence over `qdrant_url`.
    qdrant_location: str = ""

    # --- PostgreSQL ---
    database_url: str = (
        "postgresql+psycopg://documind:documind_password@localhost:5432/documind_db"
    )

    # --- Redis / Celery ---
    redis_url: str = "redis://localhost:6379/0"
    # "celery" dispatches ingestion to a worker (production); "thread" runs it in
    # a background thread inside the API process (local/demo without a broker).
    ingest_mode: Literal["celery", "thread"] = "celery"

    # --- GitHub ---
    github_token: str = ""

    # --- Ingestion / retrieval knobs ---
    workdir: str = "./workdir"
    max_repo_mb: int = 200
    max_file_kb: int = 512
    max_commits: int = 200
    max_issues: int = 500
    max_prs: int = 500
    chunk_size: int = 800
    chunk_overlap: int = 120
    initial_top_k: int = 15
    rerank_top_k: int = 5
    final_context_chunks: int = 5

    # GitHub REST base; overridable for GitHub Enterprise.
    github_api_url: str = Field(default="https://api.github.com")

    @model_validator(mode="after")
    def validate_azure_openai(self) -> Self:
        """Require only the deployments selected by the active providers."""
        if self.llm_provider != "azure" and self.embedding_provider != "azure":
            return self

        required = {
            "AZURE_OPENAI_ENDPOINT": self.azure_openai_endpoint,
            "AZURE_OPENAI_API_KEY": self.azure_openai_api_key.get_secret_value(),
            "AZURE_OPENAI_API_VERSION": self.azure_openai_api_version,
        }
        if self.llm_provider == "azure":
            required["AZURE_OPENAI_CHAT_DEPLOYMENT"] = self.azure_openai_chat_deployment
        if self.embedding_provider == "azure":
            required["AZURE_OPENAI_EMBEDDING_DEPLOYMENT"] = self.azure_openai_embedding_deployment
        missing = [name for name, value in required.items() if not value.strip()]
        if missing:
            raise ValueError(f"Missing Azure OpenAI settings: {', '.join(missing)}")

        endpoint = urlsplit(self.azure_openai_endpoint)
        if (
            endpoint.scheme != "https"
            or not endpoint.hostname
            or endpoint.username is not None
            or endpoint.path not in {"", "/"}
            or endpoint.query
            or endpoint.fragment
        ):
            raise ValueError("AZURE_OPENAI_ENDPOINT must be the HTTPS resource root")
        return self

    @property
    def embedding_api_key(self) -> str:
        """Return the API key to use for OpenAI-compatible embeddings."""
        return self.openai_embedding_api_key or self.openai_api_key

    @property
    def embedding_base_url(self) -> str:
        """Return the base URL to use for OpenAI-compatible embeddings."""
        return self.openai_embedding_base_url or self.openai_base_url


@lru_cache
def get_settings() -> Settings:
    """Return a process-wide cached Settings instance."""
    return Settings()
