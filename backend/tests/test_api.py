"""End-to-end-ish API tests using a TestClient over the in-memory database."""

from __future__ import annotations

from app.core.constants import RepoStatus
from app.schemas.chat import Citation

from tests.factories import make_repo


def test_health(client) -> None:
    """The health endpoint reports ok."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ingest_creates_repo_and_queues(client, db_session, monkeypatch) -> None:
    """Posting a URL creates a queued repo and enqueues ingestion."""
    enqueued: list[str] = []
    monkeypatch.setattr(
        "app.api.routes.repos._enqueue_ingestion", lambda repo_id: enqueued.append(repo_id)
    )

    response = client.post("/repos/ingest", json={"url": "https://github.com/acme/widget"})
    assert response.status_code == 202
    body = response.json()
    assert body["status"] == RepoStatus.QUEUED.value
    assert enqueued == [body["repo_id"]]


def test_ingest_rejects_bad_url(client) -> None:
    """A non-GitHub URL is rejected at validation time."""
    response = client.post("/repos/ingest", json={"url": "not a url"})
    assert response.status_code == 422


def test_chat_requires_ready_repo(client, db_session) -> None:
    """Chatting with a still-processing repo returns a clear 400."""
    repo = make_repo(db_session, status=RepoStatus.INDEXING.value)
    response = client.post("/chat", json={"repo_id": repo.id, "question": "hi"})
    assert response.status_code == 400


def test_chat_grounded_answer(client, db_session, monkeypatch) -> None:
    """A ready repo with retrievable context returns a grounded, cited answer."""
    repo = make_repo(db_session)

    class _Retriever:
        def retrieve(self, **_kwargs):
            return ["hit"]  # opaque; builder is faked below

    class _Builder:
        def build(self, question, hits):
            return "Auth lives in auth.py [1].", [
                Citation(content_type="code", file_path="auth.py", snippet="def login(): ...")
            ]

    monkeypatch.setattr("app.api.routes.chat.get_retriever", lambda: _Retriever())
    monkeypatch.setattr("app.api.routes.chat.get_answer_builder", lambda: _Builder())

    response = client.post("/chat", json={"repo_id": repo.id, "question": "where is auth?"})
    assert response.status_code == 200
    body = response.json()
    assert body["grounded"] is True
    assert body["sources"][0]["file_path"] == "auth.py"
    assert body["conversation_id"]


def test_chat_refuses_without_context(client, db_session, monkeypatch) -> None:
    """With no retrieved context, the answer is an honest refusal, not invention."""
    repo = make_repo(db_session)

    class _EmptyRetriever:
        def retrieve(self, **_kwargs):
            return []

    monkeypatch.setattr("app.api.routes.chat.get_retriever", lambda: _EmptyRetriever())

    response = client.post("/chat", json={"repo_id": repo.id, "question": "anything"})
    assert response.status_code == 200
    body = response.json()
    assert body["grounded"] is False
    assert body["sources"] == []
