"""Tests for retrieval orchestration and grounded answer assembly."""

from __future__ import annotations

import pytest
from app.core.errors import NoRelevantContextError
from app.generation.answer_builder import AnswerBuilder, build_context, to_citation
from app.retrieval.qdrant_client import SearchHit
from app.retrieval.retriever import Retriever, _dedupe


class _FakeEmbeddings:
    """Deterministic stand-in for an embedding provider."""

    dimension = 3

    def embed_documents(self, texts):
        """Return a fixed vector per input text."""
        return [[0.0, 0.0, 0.0] for _ in texts]

    def embed_query(self, text):
        """Return a fixed query vector."""
        return [0.1, 0.2, 0.3]


class _FakeStore:
    """Vector store stub that returns a preset list of hits."""

    def __init__(self, hits):
        """Store the canned hits to return from search."""
        self._hits = hits

    def search(self, **_kwargs):
        """Return the preset hits regardless of query."""
        return self._hits


class _FakeLLM:
    """LLM stub that echoes a fixed answer."""

    def complete(self, system_prompt, user_prompt):
        """Return a canned answer that references a citation."""
        return "Authentication is handled in auth.py [1]."


def _hit(point_id: str, text: str, path: str) -> SearchHit:
    """Build a SearchHit with a code payload for tests."""
    return SearchHit(
        point_id=point_id,
        score=0.9,
        payload={
            "content_type": "code",
            "text": text,
            "file_path": path,
            "start_line": 1,
            "end_line": 5,
            "url": None,
        },
    )


def test_dedupe_drops_repeated_text() -> None:
    """Hits sharing the same leading text are collapsed to one."""
    hits = [_hit("a", "same text here", "a.py"), _hit("b", "same text here", "b.py")]
    assert len(_dedupe(hits)) == 1


def test_retriever_returns_top_k_without_rerank(settings) -> None:
    """The retriever caps results at final_context_chunks when not reranking."""
    hits = [_hit(str(i), f"chunk {i}", f"f{i}.py") for i in range(10)]
    retriever = Retriever(_FakeStore(hits), _FakeEmbeddings(), reranker=None, settings=settings)

    out = retriever.retrieve("where is auth?", "repo-1", rerank=False, top_k=3)
    assert len(out) == 3


def test_build_context_numbers_sources() -> None:
    """Each source is rendered with a bracketed index the model can cite."""
    context = build_context([_hit("a", "def login(): ...", "auth.py")])
    assert "[1]" in context
    assert "auth.py" in context


def test_answer_builder_grounds_and_cites(settings) -> None:
    """A non-empty retrieval yields an answer plus structured citations."""
    builder = AnswerBuilder(_FakeLLM(), settings)
    answer, citations = builder.build("where is auth?", [_hit("a", "def login(): ...", "auth.py")])
    assert "[1]" in answer
    assert citations[0].file_path == "auth.py"


def test_answer_builder_refuses_without_context(settings) -> None:
    """An empty retrieval refuses instead of inventing an answer."""
    builder = AnswerBuilder(_FakeLLM(), settings)
    with pytest.raises(NoRelevantContextError):
        builder.build("anything", [])


def test_to_citation_maps_payload() -> None:
    """A search hit maps cleanly onto the Citation DTO."""
    citation = to_citation(_hit("a", "code", "x.py"))
    assert citation.file_path == "x.py"
    assert citation.start_line == 1
