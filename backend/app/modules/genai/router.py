"""FastAPI router for Stage 14 - Grounded Groq AI Financial Assistant."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.genai.schemas import (
    ActionApprovalRequest,
    ActionApprovalResponse,
    AiConversationCreate,
    AiConversationResponse,
    AiConversationSummaryResponse,
    AiConversationUpdate,
    AiStatusResponse,
    ChatMessageRequest,
    ChatResponse,
)
from app.modules.genai.service import GenAiService
from app.modules.users.models import User

router = APIRouter(prefix="/ai", tags=["generative-ai"])


def _get_service(
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> GenAiService:
    return GenAiService(db, settings)


@router.get(
    "/status",
    response_model=AiStatusResponse,
    summary="AI assistant configuration and selected Groq model",
)
def get_ai_status(
    current_user: Annotated[User, Depends(get_current_user)],  # noqa: ARG001
    service: Annotated[GenAiService, Depends(_get_service)],
) -> AiStatusResponse:
    return service.get_status()


@router.get(
    "/conversations",
    response_model=list[AiConversationSummaryResponse],
    summary="List the authenticated user's AI conversations",
)
def list_conversations(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[GenAiService, Depends(_get_service)],
) -> list[AiConversationSummaryResponse]:
    return service.list_conversations(current_user.id)


@router.post(
    "/conversations",
    response_model=AiConversationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_conversation(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[GenAiService, Depends(_get_service)],
    body: AiConversationCreate | None = None,
) -> AiConversationResponse:
    return service.create_conversation(current_user.id, body.title if body else None)


@router.get(
    "/conversations/{conversation_id}",
    response_model=AiConversationResponse,
)
def get_conversation(
    conversation_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[GenAiService, Depends(_get_service)],
) -> AiConversationResponse:
    return service.get_conversation(current_user.id, conversation_id)


@router.patch(
    "/conversations/{conversation_id}",
    response_model=AiConversationResponse,
)
def rename_conversation(
    conversation_id: UUID,
    body: AiConversationUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[GenAiService, Depends(_get_service)],
) -> AiConversationResponse:
    return service.rename_conversation(current_user.id, conversation_id, body.title)


@router.delete(
    "/conversations/{conversation_id}",
    response_model=None,
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_conversation(
    conversation_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[GenAiService, Depends(_get_service)],
) -> None:
    service.delete_conversation(current_user.id, conversation_id)


@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=ChatResponse,
    summary="Send a natural-language question grounded in the user's financial data",
)
def send_message(
    conversation_id: UUID,
    body: ChatMessageRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[GenAiService, Depends(_get_service)],
) -> ChatResponse:
    return service.send_message(current_user.id, conversation_id, body.content)


@router.post(
    "/conversations/{conversation_id}/actions/approve",
    response_model=ActionApprovalResponse,
    summary="Explicitly approve or reject an AI-proposed action plan",
)
def resolve_pending_action(
    conversation_id: UUID,
    body: ActionApprovalRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[GenAiService, Depends(_get_service)],
) -> ActionApprovalResponse:
    return service.resolve_pending_action(
        current_user.id,
        conversation_id,
        proposal_id=body.proposal_id,
        approved=body.approved,
        decision_notes=body.decision_notes,
    )
