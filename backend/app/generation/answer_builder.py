"""Assemble retrieved chunks into a grounded, cited answer.

Each chunk becomes a numbered context block whose label the model is told to
cite; the same chunks are returned as structured citations so the client can
render source cards. When retrieval is empty we refuse instead of calling the
LLM, which is what keeps answers from being hallucinated.
"""

from __future__ import annotations

from app.core.config import Settings, get_settings
from app.core.constants import ContentType
from app.core.errors import NoRelevantContextError
from app.generation.llm import LLMClient, get_llm
from app.generation.prompts import SYSTEM_PROMPT, build_user_prompt
from app.retrieval.qdrant_client import SearchHit
from app.schemas.chat import Citation

_SNIPPET_CHARS = 400


def _source_label(payload: dict) -> str:
    """Build a short human label for a source (used in the context header)."""
    content_type = payload.get("content_type")
    if content_type in (ContentType.ISSUE.value, ContentType.PR.value):
        kind = "issue" if content_type == ContentType.ISSUE.value else "PR"
        return f"({kind}) #{payload.get('number')}"
    if content_type in (ContentType.COMMIT_MSG.value, ContentType.RELEASE_NOTE.value):
        return f"({content_type})"
    path = payload.get("file_path") or "unknown"
    start, end = payload.get("start_line"), payload.get("end_line")
    span = f":{start}-{end}" if start and end else ""
    return f"({content_type}) {path}{span}"


def build_context(hits: list[SearchHit]) -> str:
    """Render hits into a numbered, labeled context block for the prompt."""
    blocks: list[str] = []
    for index, hit in enumerate(hits, start=1):
        text = hit.payload.get("text", "")
        blocks.append(f"[{index}] {_source_label(hit.payload)}\n{text}")
    return "\n\n---\n\n".join(blocks)


def to_citation(hit: SearchHit) -> Citation:
    """Convert a search hit into a structured Citation for the response."""
    payload = hit.payload
    snippet = payload.get("text", "")[:_SNIPPET_CHARS]
    return Citation(
        content_type=ContentType(payload.get("content_type", ContentType.CODE.value)),
        file_path=payload.get("file_path"),
        start_line=payload.get("start_line"),
        end_line=payload.get("end_line"),
        number=payload.get("number"),
        url=payload.get("url"),
        snippet=snippet,
        score=hit.score,
    )


class AnswerBuilder:
    """Turns retrieved chunks into a grounded answer with citations."""

    def __init__(self, llm: LLMClient, settings: Settings) -> None:
        """Wire the answer builder to the LLM client and settings."""
        self._llm = llm
        self._settings = settings

    def build(self, question: str, hits: list[SearchHit]) -> tuple[str, list[Citation]]:
        """Generate an answer grounded in `hits`; refuse if there are none."""
        if not hits:
            raise NoRelevantContextError()
        context = build_context(hits)
        answer = self._llm.complete(SYSTEM_PROMPT, build_user_prompt(context, question))
        citations = [to_citation(hit) for hit in hits]
        return answer, citations


def get_answer_builder(settings: Settings | None = None) -> AnswerBuilder:
    """Build an AnswerBuilder from configured components."""
    settings = settings or get_settings()
    return AnswerBuilder(llm=get_llm(settings), settings=settings)
