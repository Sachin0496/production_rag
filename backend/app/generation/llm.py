"""Single OpenAI-compatible chat client used for every provider.

Because OpenAI, Groq, Ollama, and custom gateways all expose the same
`/chat/completions` contract, switching provider is purely configuration: point
`OPENAI_BASE_URL` / `OPENAI_API_KEY` / `LLM_MODEL` at the desired backend.
"""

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
        self._client = None

    def _ensure_client(self):
        """Create and cache the OpenAI SDK client on first use."""
        if self._client is None:
            from openai import OpenAI

            self._client = OpenAI(
                base_url=self._settings.openai_base_url,
                # Some local gateways (e.g. Ollama) ignore the key but require a value.
                api_key=self._settings.openai_api_key or "not-needed",
                timeout=self._settings.llm_timeout_seconds,
            )
        return self._client

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        """Return the model's reply to a system+user prompt pair."""
        client = self._ensure_client()
        try:
            response = client.chat.completions.create(
                model=self._settings.llm_model,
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
