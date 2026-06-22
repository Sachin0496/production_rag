"""Grounded chat endpoint: retrieve -> generate -> cite -> persist."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_repo_or_404
from app.core.constants import RepoStatus
from app.core.errors import NoRelevantContextError, ValidationError
from app.db.models import Conversation, Message
from app.generation.answer_builder import get_answer_builder
from app.retrieval.retriever import get_retriever
from app.schemas.chat import ChatRequest, ChatResponse

router = APIRouter(tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
def chat(payload: ChatRequest, db: Session = Depends(get_db)) -> ChatResponse:
    """Answer a question about a repository, grounded in retrieved context."""
    repo = get_repo_or_404(db, payload.repo_id)
    if repo.status != RepoStatus.READY.value:
        raise ValidationError(
            f"Repository is not ready for questions (status: {repo.status})."
        )

    hits = get_retriever().retrieve(
        query=payload.question,
        repo_id=repo.id,
        content_types=payload.content_types,
        top_k=payload.top_k,
        rerank=payload.rerank,
    )

    conversation = _resolve_conversation(db, repo.id, payload.conversation_id)

    try:
        answer, citations = get_answer_builder().build(payload.question, hits)
        grounded = True
    except NoRelevantContextError as exc:
        answer, citations, grounded = exc.message, [], False

    _persist_turn(db, conversation.id, payload.question, answer, citations)
    return ChatResponse(
        answer=answer,
        sources=citations,
        conversation_id=conversation.id,
        grounded=grounded,
    )


def _resolve_conversation(db: Session, repo_id: str, conversation_id: str | None) -> Conversation:
    """Load an existing conversation or start a new one for the repository."""
    if conversation_id:
        existing = db.get(Conversation, conversation_id)
        if existing is not None:
            return existing
    conversation = Conversation(repo_id=repo_id)
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return conversation


def _persist_turn(db: Session, conversation_id: str, question: str, answer: str, citations) -> None:
    """Save the user question and assistant answer (with sources) to history."""
    db.add(Message(conversation_id=conversation_id, role="user", content=question))
    db.add(
        Message(
            conversation_id=conversation_id,
            role="assistant",
            content=answer,
            sources_json=[c.model_dump(mode="json") for c in citations],
        )
    )
    db.commit()
