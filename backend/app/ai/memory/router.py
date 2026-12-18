"""Authenticated customer memory review, correction, and deletion endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.memory.repository import MemoryRepository
from app.ai.memory.schemas import (
    CustomerMemoryItem,
    MemoryContextBundle,
    MemoryDeleteResult,
)
from app.ai.memory.service import MemoryService
from app.core.database import get_db_session
from app.core.exceptions import NotFoundError
from app.core.redis import redis_manager
from app.modules.auth.dependencies import get_current_user
from app.modules.users.models import User

memory_router = APIRouter(prefix="/ai/memory", tags=["AI Memory Privacy"])


class MemoryCorrectRequest(BaseModel):
    """Customer request to correct a stored preference or memory item."""

    content: str = Field(min_length=3, max_length=500)


def _get_memory_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> MemoryService:
    return MemoryService(
        repository=MemoryRepository(session),
        redis_client=redis_manager.client,
    )


@memory_router.get(
    "",
    response_model=MemoryContextBundle,
    status_code=status.HTTP_200_OK,
    summary="Review active memories stored for the authenticated customer",
)
async def list_own_memories(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[MemoryService, Depends(_get_memory_service)],
    conversation_id: Annotated[str, Query(min_length=1, max_length=64)] = "default",
    max_memories: Annotated[int, Query(ge=1, le=20)] = 10,
) -> MemoryContextBundle:
    return await service.load_context(
        user_id=str(current_user.id),
        conversation_id=conversation_id,
        max_memories=max_memories,
    )


@memory_router.patch(
    "/{memory_id}",
    response_model=CustomerMemoryItem,
    status_code=status.HTTP_200_OK,
    summary="Correct an existing memory item owned by the authenticated customer",
)
async def correct_own_memory(
    memory_id: uuid.UUID,
    payload: MemoryCorrectRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[MemoryService, Depends(_get_memory_service)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> CustomerMemoryItem:
    updated = await service.correct_memory(
        user_id=current_user.id,
        memory_id=memory_id,
        new_content=payload.content,
        source_reference=f"user:{current_user.id}",
    )
    if updated is None:
        raise NotFoundError("Memory item not found.")
    await session.commit()
    return updated


@memory_router.delete(
    "",
    response_model=MemoryDeleteResult,
    status_code=status.HTTP_200_OK,
    summary="Delete all stored AI memories and summaries for the authenticated customer",
)
async def delete_own_memories(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[MemoryService, Depends(_get_memory_service)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    conversation_id: Annotated[str | None, Query(max_length=64)] = None,
) -> MemoryDeleteResult:
    res = await service.delete_customer_memory(
        user_id=current_user.id,
        conversation_id=conversation_id,
    )
    await session.commit()
    return res
