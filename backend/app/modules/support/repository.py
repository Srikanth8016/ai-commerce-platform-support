"""Async SQLAlchemy repository for support tickets, messages, escalations, and audits."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.support.models import (
    SupportEscalation,
    SupportTicket,
    SupportTicketAuditLog,
    SupportTicketMessage,
    SupportTicketPriority,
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

    async def add_audit_log(
        self, entry: SupportTicketAuditLog
    ) -> SupportTicketAuditLog:
        self._session.add(entry)
        await self._session.flush()
        return entry

    async def get_by_id(
        self, ticket_id: uuid.UUID, *, for_update: bool = False
    ) -> SupportTicket | None:
        stmt = (
            select(SupportTicket)
            .options(
                selectinload(SupportTicket.messages),
                selectinload(SupportTicket.audit_logs),
            )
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
            .options(
                selectinload(SupportTicket.messages),
                selectinload(SupportTicket.audit_logs),
            )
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

    async def get_open_escalation_for_ticket(
        self, ticket_id: uuid.UUID
    ) -> SupportEscalation | None:
        stmt = select(SupportEscalation).where(
            SupportEscalation.ticket_id == ticket_id,
            SupportEscalation.status == "open",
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
        priority: SupportTicketPriority | None = None,
        category: str | None = None,
        assigned_agent_id: uuid.UUID | None = None,
        search: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[SupportTicket], int]:
        conditions: list[Any] = []
        if status is not None:
            conditions.append(SupportTicket.status == status.value)
        if priority is not None:
            conditions.append(SupportTicket.priority == priority.value)
        if category and category.strip():
            conditions.append(SupportTicket.category == category.strip())
        if assigned_agent_id is not None:
            conditions.append(SupportTicket.assigned_agent_id == assigned_agent_id)
        if search and search.strip():
            pattern = f"%{search.strip()}%"
            conditions.append(
                or_(
                    SupportTicket.ticket_number.ilike(pattern),
                    SupportTicket.subject.ilike(pattern),
                    SupportTicket.order_reference.ilike(pattern),
                )
            )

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

    async def get_admin_summary(
        self,
        *,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ) -> dict[str, Any]:
        """Compute database-backed ticket counts, distributions, and avg resolution time."""
        conditions: list[Any] = []
        if date_from is not None:
            conditions.append(SupportTicket.created_at >= date_from)
        if date_to is not None:
            conditions.append(SupportTicket.created_at <= date_to)

        status_stmt = (
            select(SupportTicket.status, func.count(SupportTicket.id))
            .where(*conditions)
            .group_by(SupportTicket.status)
        )
        status_rows = (await self._session.execute(status_stmt)).all()
        status_dist = {s.value: 0 for s in SupportTicketStatus}
        for st, count in status_rows:
            status_dist[str(st)] = int(count)

        priority_stmt = (
            select(SupportTicket.priority, func.count(SupportTicket.id))
            .where(*conditions)
            .group_by(SupportTicket.priority)
        )
        priority_rows = (await self._session.execute(priority_stmt)).all()
        priority_dist = {p.value: 0 for p in SupportTicketPriority}
        for pr, count in priority_rows:
            priority_dist[str(pr)] = int(count)

        avg_stmt = select(
            func.avg(
                func.extract(
                    "epoch",
                    SupportTicket.resolved_at - SupportTicket.created_at,
                )
            )
        ).where(
            *conditions,
            SupportTicket.resolved_at.is_not(None),
        )
        avg_seconds = (await self._session.execute(avg_stmt)).scalar_one_or_none()
        avg_hours = (
            round(float(avg_seconds) / 3600.0, 2)
            if avg_seconds is not None
            else None
        )

        return {
            "status_distribution": status_dist,
            "priority_distribution": priority_dist,
            "average_resolution_time_hours": avg_hours,
        }

    async def save(self, ticket: SupportTicket) -> SupportTicket:
        self._session.add(ticket)
        await self._session.flush()
        return ticket
