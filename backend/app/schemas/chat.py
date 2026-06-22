"""DTOs for the grounded chat endpoint."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.core.constants import ContentType


class Citation(BaseModel):
    """A single source backing part of an answer; rendered as a citation card."""

    content_type: ContentType
    file_path: str | None = None
    start_line: int | None = None
    end_line: int | None = None
    number: int | None = None  # issue / PR number
    url: str | None = None
    snippet: str
    score: float | None = None


class ChatRequest(BaseModel):
    """Question against a single ingested repository."""

    repo_id: str
    question: str = Field(..., min_length=1)
    content_types: list[ContentType] | None = Field(
        default=None,
        description="Restrict retrieval to these source kinds (default: all).",
    )
    top_k: int | None = Field(default=None, ge=1, le=50)
    rerank: bool | None = Field(default=None, description="Override the default reranking setting.")
    conversation_id: str | None = None


class ChatResponse(BaseModel):
    """Grounded answer plus the citations it was built from."""

    answer: str
    sources: list[Citation]
    conversation_id: str
    grounded: bool = Field(description="False when no relevant context was found.")
