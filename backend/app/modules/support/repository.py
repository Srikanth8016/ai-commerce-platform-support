"""Async SQLAlchemy repository for support tickets and escalations."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.support.models import (
    SupportEscalation,
    SupportTicket,
    SupportTicketMessage,
    SupportTicketStatus,
)


class SupportRepository:
    """Data access layer for customer and admin support ticket operations."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add_ticket(self, ticket: SupportTicket) -> SupportTicket:
        self._session.add(ticket)
        await self._session.flush()
        return ticket

    async def add_message(self, msg: SupportTicketMessage) -> SupportTicketMessage:
        self._session.add(msg)
        await self._session.flush()
        return msg

    async def add_escalation(self, esc: SupportEscalation) -> SupportEscalation:
        self._session.add(esc)
        await self._session.flush()
        return esc

    async def get_by_id(
        self, ticket_id: uuid.UUID, *, for_update: bool = False
    ) -> SupportTicket | None:
        stmt = (
            select(SupportTicket)
            .options(selectinload(SupportTicket.messages))
            .where(SupportTicket.id == ticket_id)
        )
        if for_update:
            stmt = stmt.with_for_update()
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_by_number(
        self, ticket_number: str, *, for_update: bool = False
    ) -> SupportTicket | None:
        stmt = (
            select(SupportTicket)
            .options(selectinload(SupportTicket.messages))
            .where(SupportTicket.ticket_number == ticket_number.upper())
        )
        if for_update:
            stmt = stmt.with_for_update()
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_by_idempotency_key(
        self, idempotency_key: str
    ) -> SupportTicket | None:
        stmt = (
            select(SupportTicket)
            .options(selectinload(SupportTicket.messages))
            .where(SupportTicket.idempotency_key == idempotency_key)
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def list_for_user(
        self,
        user_id: uuid.UUID,
        *,
        status: SupportTicketStatus | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[SupportTicket], int]:
        conditions: list[Any] = [SupportTicket.user_id == user_id]
        if status is not None:
            conditions.append(SupportTicket.status == status.value)

        total_stmt = (
            select(func.count()).select_from(SupportTicket).where(*conditions)
        )
        total = int((await self._session.execute(total_stmt)).scalar_one())

        stmt = (
            select(SupportTicket)
            .options(selectinload(SupportTicket.messages))
            .where(*conditions)
            .order_by(SupportTicket.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        items = list((await self._session.execute(stmt)).scalars().unique().all())
        return items, total

    async def list_admin(
        self,
        *,
        status: SupportTicketStatus | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[SupportTicket], int]:
        conditions: list[Any] = []
        if status is not None:
            conditions.append(SupportTicket.status == status.value)

        total_stmt = (
            select(func.count()).select_from(SupportTicket).where(*conditions)
        )
        total = int((await self._session.execute(total_stmt)).scalar_one())

        stmt = (
            select(SupportTicket)
            .options(selectinload(SupportTicket.messages))
            .where(*conditions)
            .order_by(SupportTicket.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        items = list((await self._session.execute(stmt)).scalars().unique().all())
        return items, total

    async def save(self, ticket: SupportTicket) -> SupportTicket:
        self._session.add(ticket)
        await self._session.flush()
        return ticket
