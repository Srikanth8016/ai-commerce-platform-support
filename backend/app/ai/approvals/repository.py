"""Async PostgreSQL repository for HITL approvals, history, and checkpoints."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.approvals.models import (
    HITLApprovalHistoryRecord,
    HITLApprovalRecord,
    HITLApprovalStatus,
)


class ApprovalRepository:
    """Transactional persistence for HITL approval requests and immutable history."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add_approval(self, record: HITLApprovalRecord) -> HITLApprovalRecord:
        self._session.add(record)
        await self._session.flush()
        return record

    async def add_history(
        self, entry: HITLApprovalHistoryRecord
    ) -> HITLApprovalHistoryRecord:
        self._session.add(entry)
        await self._session.flush()
        return entry

    async def get_by_id(
        self, approval_id: uuid.UUID, *, for_update: bool = False
    ) -> HITLApprovalRecord | None:
        stmt = select(HITLApprovalRecord).where(HITLApprovalRecord.id == approval_id)
        if for_update:
            stmt = stmt.with_for_update()
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_by_request_id(
        self, request_id: str, *, for_update: bool = False
    ) -> HITLApprovalRecord | None:
        stmt = select(HITLApprovalRecord).where(
            HITLApprovalRecord.request_id == request_id
        )
        if for_update:
            stmt = stmt.with_for_update()
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_by_thread_id(
        self, thread_id: str, *, for_update: bool = False
    ) -> HITLApprovalRecord | None:
        stmt = (
            select(HITLApprovalRecord)
            .where(HITLApprovalRecord.thread_id == thread_id)
            .order_by(HITLApprovalRecord.created_at.desc())
            .limit(1)
        )
        if for_update:
            stmt = stmt.with_for_update()
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def list_approvals(
        self,
        *,
        status: HITLApprovalStatus | None = None,
        operation_type: str | None = None,
        assigned_reviewer_id: uuid.UUID | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[HITLApprovalRecord], int]:
        conditions: list[Any] = []
        if status is not None:
            conditions.append(HITLApprovalRecord.status == status.value)
        if operation_type is not None:
            conditions.append(HITLApprovalRecord.operation_type == operation_type)
        if assigned_reviewer_id is not None:
            conditions.append(
                HITLApprovalRecord.assigned_reviewer_id == assigned_reviewer_id
            )

        total_stmt = (
            select(func.count()).select_from(HITLApprovalRecord).where(*conditions)
        )
        total = int((await self._session.execute(total_stmt)).scalar_one())

        stmt = (
            select(HITLApprovalRecord)
            .where(*conditions)
            .order_by(HITLApprovalRecord.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        items = list((await self._session.execute(stmt)).scalars().all())
        return items, total

    async def list_history(
        self, approval_id: uuid.UUID
    ) -> list[HITLApprovalHistoryRecord]:
        stmt = (
            select(HITLApprovalHistoryRecord)
            .where(HITLApprovalHistoryRecord.approval_id == approval_id)
            .order_by(HITLApprovalHistoryRecord.created_at.asc())
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def save(self, record: HITLApprovalRecord) -> HITLApprovalRecord:
        self._session.add(record)
        await self._session.flush()
        return record
