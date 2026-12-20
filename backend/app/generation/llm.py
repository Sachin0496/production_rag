"""Lazy chat client for Azure OpenAI and OpenAI-compatible gateways."""

from __future__ import annotations

from app.core.config import Settings, get_settings
from app.core.errors import UpstreamServiceError
from app.core.logging import get_logger

logger = get_logger(__name__)


class LLMClient:
    """Wrapper over an OpenAI-compatible chat-completions endpoint."""

    def __init__(self, settings: Settings) -> None:
        """Configure the client; the SDK connection is created lazily."""
        self._settings = settings
        self._model = (
            settings.azure_openai_chat_deployment
            if settings.llm_provider == "azure"
            else settings.llm_model
        )
        self._client = None

    def _ensure_client(self):
        """Create and cache the OpenAI SDK client on first use."""
        if self._client is not None:
            return self._client

        from openai import AzureOpenAI, OpenAI

        settings = self._settings
        if settings.llm_provider == "azure":
            self._client = AzureOpenAI(
                azure_endpoint=settings.azure_openai_endpoint,
                api_key=settings.azure_openai_api_key.get_secret_value(),
                api_version=settings.azure_openai_api_version,
                timeout=settings.llm_timeout_seconds,
            )
        else:
            self._client = OpenAI(
                base_url=settings.openai_base_url,
                # Some local gateways (e.g. Ollama) ignore the key but require a value.
                api_key=settings.openai_api_key or "not-needed",
                timeout=settings.llm_timeout_seconds,
            )
        return self._client

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        """Return the model's reply to a system+user prompt pair."""
        client = self._ensure_client()
        try:
            response = client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=self._settings.llm_temperature,
                max_tokens=self._settings.llm_max_tokens,
            )
        except Exception as exc:  # noqa: BLE001 - normalise SDK/transport errors
            raise UpstreamServiceError(f"LLM request failed: {exc}") from exc

        content = response.choices[0].message.content if response.choices else None
        if not content:
            raise UpstreamServiceError("The LLM returned an empty response.")
        return content.strip()


_llm: LLMClient | None = None


def get_llm(settings: Settings | None = None) -> LLMClient:
    """Return a process-wide LLM client (created once)."""
    global _llm
    if _llm is None:
        _llm = LLMClient(settings or get_settings())
    return _llm
