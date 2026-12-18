"""Versioned HTTP endpoints for the customer AI shopping and support assistant."""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.database import get_db_session
from app.core.redis import RedisManager, redis_manager
from app.modules.ai.schemas import (
    AiChatRequest,
    AiChatResponse,
    AiConversationDetail,
    AiConversationSummary,
    AiStatusResponse,
)
from app.modules.ai.service import AiAssistantService
from app.modules.auth.dependencies import get_request_settings, require_authenticated_user
from app.modules.users.models import User

router = APIRouter(prefix="/ai", tags=["AI Assistant"])


def get_ai_redis_manager() -> RedisManager:
    """Provide the RedisManager singleton for conversation persistence."""
    return redis_manager


def get_ai_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_request_settings)],
    redis: Annotated[RedisManager, Depends(get_ai_redis_manager)],
) -> AiAssistantService:
    """Provide an AiAssistantService bound to the current request."""
    return AiAssistantService(session=session, settings=settings, redis=redis)


@router.get(
    "/status",
    response_model=AiStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Check whether the backend AI assistant is configured",
)
async def get_ai_status(
    service: Annotated[AiAssistantService, Depends(get_ai_service)],
) -> AiStatusResponse:
    """Return whether Groq LLM integration is configured on the backend."""
    return service.get_status()


@router.post(
    "/chat",
    response_model=AiChatResponse,
    status_code=status.HTTP_200_OK,
    summary="Send a message to the AI shopping and support assistant",
)
async def send_ai_chat_message(
    payload: AiChatRequest,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[AiAssistantService, Depends(get_ai_service)],
) -> AiChatResponse:
    """Send a customer message to Groq grounded in verified catalog and order data."""
    return await service.chat(user=current_user, payload=payload)


@router.get(
    "/conversations",
    response_model=list[AiConversationSummary],
    status_code=status.HTTP_200_OK,
    summary="List authenticated customer's AI conversations",
)
async def list_ai_conversations(
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[AiAssistantService, Depends(get_ai_service)],
) -> list[AiConversationSummary]:
    """Return recent AI conversations owned by the authenticated customer."""
    return await service.list_conversations(current_user.id)


@router.get(
    "/conversations/{conversation_id}",
    response_model=AiConversationDetail,
    status_code=status.HTTP_200_OK,
    summary="Get messages for an authenticated customer's AI conversation",
)
async def get_ai_conversation(
    conversation_id: str,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[AiAssistantService, Depends(get_ai_service)],
) -> AiConversationDetail:
    """Return stored messages for a conversation owned by the customer."""
    return await service.get_conversation(
        user_id=current_user.id,
        conversation_id=conversation_id,
    )
