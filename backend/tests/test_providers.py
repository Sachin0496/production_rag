"""Exercise the installed OpenAI SDK without sending requests over the network."""

from __future__ import annotations

import json

import httpx
import pytest
from app.core.config import Settings
from app.generation.llm import LLMClient
from app.ingestion import embeddings
from pydantic import ValidationError

AZURE = {
    "azure_openai_endpoint": "https://example.openai.azure.com/",
    "azure_openai_api_key": "azure-test-key",
    "azure_openai_api_version": "2024-10-21",
    "azure_openai_chat_deployment": "chat-west",
    "azure_openai_embedding_deployment": "vectors-west",
}


@pytest.fixture
def requests(monkeypatch: pytest.MonkeyPatch) -> list[httpx.Request]:
    """Capture requests after SDK authentication, deployment routing and serialization."""
    sent: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        if request.url.path.endswith("/embeddings"):
            inputs = json.loads(request.content)["input"]
            data = [
                {"object": "embedding", "index": i, "embedding": [float(i), 1.0]}
                for i in range(len(inputs))
            ]
            return httpx.Response(200, json={"object": "list", "data": data})
        message = {"role": "assistant", "content": "  A grounded reply.  "}
        return httpx.Response(200, json={"choices": [{"index": 0, "message": message}]})

    transport = httpx.MockTransport(respond)
    monkeypatch.setattr(
        httpx.HTTPTransport, "handle_request", lambda _, request: transport.handle_request(request)
    )
    monkeypatch.setattr(embeddings, "_embeddings", None)
    monkeypatch.delenv("AZURE_OPENAI_AD_TOKEN", raising=False)
    return sent


def test_azure_routes_chat_and_embeddings_to_separate_deployments(requests, monkeypatch):
    for field, value in AZURE.items():
        monkeypatch.setenv(field.upper(), value)
    monkeypatch.setenv("LLM_PROVIDER", "azure")
    monkeypatch.setenv("EMBEDDING_PROVIDER", "azure")
    settings = Settings(
        embedding_dim=2, openai_api_key="unrelated-test-key", llm_timeout_seconds=17
    )
    llm = LLMClient(settings)
    vectors = embeddings.get_embeddings(settings)
    assert not requests
    assert llm.complete("Be precise", "Explain") == "A grounded reply."
    assert vectors.embed_documents(["one", "two"]) == [[0.0, 1.0], [1.0, 1.0]]
    assert vectors.embed_query("question") == [0.0, 1.0]
    assert vectors.dimension == 2
    assert [r.url.path for r in requests] == [
        "/openai/deployments/chat-west/chat/completions",
        "/openai/deployments/vectors-west/embeddings",
        "/openai/deployments/vectors-west/embeddings",
    ]
    for request in requests:
        assert request.url.host == "example.openai.azure.com"
        assert request.url.params["api-version"] == "2024-10-21"
        assert request.headers["api-key"] == "azure-test-key"
    assert requests[0].extensions["timeout"]["read"] == 17
    assert json.loads(requests[0].content)["model"] == "chat-west"
    assert json.loads(requests[1].content)["model"] == "vectors-west"


@pytest.mark.parametrize("field", AZURE)
def test_missing_azure_configuration_names_the_field_without_exposing_secrets(field):
    config = {**AZURE, field: "  "}
    with pytest.raises(ValidationError) as exc:
        Settings(llm_provider="azure", embedding_provider="azure", **config)
    assert field.upper() in str(exc.value)
    assert "azure-test-key" not in str(exc.value)


@pytest.mark.parametrize("endpoint", ["http://example.com", "https://example.com/openai/v1"])
def test_azure_requires_an_https_resource_endpoint(endpoint):
    config = {**AZURE, "azure_openai_endpoint": endpoint}
    with pytest.raises(ValidationError, match="AZURE_OPENAI_ENDPOINT"):
        Settings(llm_provider="azure", **config)


def test_azure_chat_can_keep_local_embeddings(requests):
    config = {**AZURE, "azure_openai_embedding_deployment": ""}
    settings = Settings(llm_provider="azure", embedding_provider="local", **config)
    assert isinstance(embeddings.get_embeddings(settings), embeddings.LocalEmbeddings)
    assert LLMClient(settings).complete("system", "user") == "A grounded reply."
    assert len(requests) == 1


@pytest.mark.parametrize("provider", ["openai", "groq", "ollama", "custom"])
def test_azure_embeddings_do_not_change_chat_credentials(requests, provider):
    config = {**AZURE, "azure_openai_chat_deployment": ""}
    settings = Settings(
        llm_provider=provider,
        openai_api_key="" if provider == "ollama" else "gateway-test-key",
        openai_base_url="https://gateway.example/v1",
        embedding_provider="azure",
        **config,
    )
    LLMClient(settings).complete("system", "user")
    embeddings.get_embeddings(settings).embed_query("query")
    chat, query = requests
    assert str(chat.url) == "https://gateway.example/v1/chat/completions"
    key = "not-needed" if provider == "ollama" else "gateway-test-key"
    assert chat.headers["authorization"] == f"Bearer {key}"
    assert "api-key" not in chat.headers
    assert query.headers["api-key"] == "azure-test-key"


def test_openai_embedding_overrides_still_apply(requests):
    settings = Settings(
        embedding_provider="openai",
        openai_embedding_base_url="https://vectors.example/v1",
        openai_embedding_api_key="embedding-test-key",
        embedding_model="small-model",
        **AZURE,
    )
    embeddings.get_embeddings(settings).embed_documents(["one"])
    (request,) = requests
    assert str(request.url) == "https://vectors.example/v1/embeddings"
    assert request.headers["authorization"] == "Bearer embedding-test-key"
    assert json.loads(request.content)["model"] == "small-model"
