"""Async PostgreSQL repository for customer-isolated conversation memory."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import delete, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.memory.models import (
    ConversationSummaryRecord,
    CustomerMemoryRecord,
    MemoryCategory,
    MemoryType,
)


class MemoryRepository:
    """Customer-scoped persistence for summaries, long-term, and episodic memory."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def upsert_summary(
        self,
        *,
        user_id: uuid.UUID,
        conversation_id: str,
        summary_text: str,
        main_topics: list[str],
        resolved_issues: list[str],
        pending_issues: list[str],
        referenced_ids: dict[str, Any],
    ) -> ConversationSummaryRecord:
        stmt = (
            select(ConversationSummaryRecord)
            .where(
                ConversationSummaryRecord.user_id == user_id,
                ConversationSummaryRecord.conversation_id == conversation_id,
            )
            .order_by(ConversationSummaryRecord.version.desc())
            .limit(1)
        )
        existing = (await self._session.execute(stmt)).scalar_one_or_none()
        if existing is not None:
            existing.summary_text = summary_text
            existing.main_topics = main_topics
            existing.resolved_issues = resolved_issues
            existing.pending_issues = pending_issues
            existing.referenced_ids = referenced_ids
            existing.version += 1
            self._session.add(existing)
            await self._session.flush()
            return existing

        record = ConversationSummaryRecord(
            conversation_id=conversation_id,
            user_id=user_id,
            summary_text=summary_text,
            main_topics=main_topics,
            resolved_issues=resolved_issues,
            pending_issues=pending_issues,
            referenced_ids=referenced_ids,
            version=1,
        )
        self._session.add(record)
        await self._session.flush()
        return record

    async def get_latest_summary(
        self, *, user_id: uuid.UUID, conversation_id: str | None = None
    ) -> ConversationSummaryRecord | None:
        conditions: list[Any] = [ConversationSummaryRecord.user_id == user_id]
        if conversation_id is not None:
            conditions.append(
                ConversationSummaryRecord.conversation_id == conversation_id
            )
        stmt = (
            select(ConversationSummaryRecord)
            .where(*conditions)
            .order_by(ConversationSummaryRecord.updated_at.desc())
            .limit(1)
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def add_or_supersede_memory(
        self,
        *,
        record: CustomerMemoryRecord,
        supersede_same_category: bool = False,
    ) -> tuple[CustomerMemoryRecord, bool]:
        """Deduplicate exact content or supersede conflicting preference in category."""
        now = datetime.now(UTC)
        dup_stmt = select(CustomerMemoryRecord).where(
            CustomerMemoryRecord.user_id == record.user_id,
            CustomerMemoryRecord.memory_type == record.memory_type,
            CustomerMemoryRecord.category == record.category,
            CustomerMemoryRecord.content == record.content,
            CustomerMemoryRecord.is_deleted.is_(False),
            or_(
                CustomerMemoryRecord.expires_at.is_(None),
                CustomerMemoryRecord.expires_at > now,
            ),
        )
        existing = (await self._session.execute(dup_stmt)).scalar_one_or_none()
        if existing is not None:
            existing.confidence = max(existing.confidence, record.confidence)
            existing.expires_at = record.expires_at
            self._session.add(existing)
            await self._session.flush()
            return existing, False

        if supersede_same_category:
            await self._session.execute(
                update(CustomerMemoryRecord)
                .where(
                    CustomerMemoryRecord.user_id == record.user_id,
                    CustomerMemoryRecord.category == record.category,
                    CustomerMemoryRecord.is_deleted.is_(False),
                )
                .values(is_deleted=True)
            )

        self._session.add(record)
        await self._session.flush()
        return record, True

    async def list_active_memories(
        self,
        *,
        user_id: uuid.UUID,
        memory_type: MemoryType | None = None,
        category: MemoryCategory | None = None,
        limit: int = 10,
    ) -> list[CustomerMemoryRecord]:
        now = datetime.now(UTC)
        conditions: list[Any] = [
            CustomerMemoryRecord.user_id == user_id,
            CustomerMemoryRecord.is_deleted.is_(False),
            or_(
                CustomerMemoryRecord.expires_at.is_(None),
                CustomerMemoryRecord.expires_at > now,
            ),
        ]
        if memory_type is not None:
            conditions.append(CustomerMemoryRecord.memory_type == memory_type.value)
        if category is not None:
            conditions.append(CustomerMemoryRecord.category == category.value)

        stmt = (
            select(CustomerMemoryRecord)
            .where(*conditions)
            .order_by(
                CustomerMemoryRecord.confidence.desc(),
                CustomerMemoryRecord.updated_at.desc(),
            )
            .limit(limit)
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def update_memory_content(
        self,
        *,
        memory_id: uuid.UUID,
        user_id: uuid.UUID,
        new_content: str,
        source_reference: str,
    ) -> CustomerMemoryRecord | None:
        stmt = select(CustomerMemoryRecord).where(
            CustomerMemoryRecord.id == memory_id,
            CustomerMemoryRecord.user_id == user_id,
            CustomerMemoryRecord.is_deleted.is_(False),
        )
        rec = (await self._session.execute(stmt)).scalar_one_or_none()
        if rec is None:
            return None
        rec.content = new_content
        rec.source_reference = source_reference
        self._session.add(rec)
        await self._session.flush()
        return rec

    async def expire_stale_memories(self, *, now: datetime | None = None) -> int:
        cutoff = now or datetime.now(UTC)
        stmt = (
            update(CustomerMemoryRecord)
            .where(
                CustomerMemoryRecord.is_deleted.is_(False),
                CustomerMemoryRecord.expires_at.is_not(None),
                CustomerMemoryRecord.expires_at <= cutoff,
            )
            .values(is_deleted=True)
        )
        res = await self._session.execute(stmt)
        await self._session.flush()
        return int(getattr(res, "rowcount", 0) or 0)

    async def delete_customer_memories(
        self,
        *,
        user_id: uuid.UUID,
        memory_id: uuid.UUID | None = None,
    ) -> tuple[int, int]:
        """Hard-delete customer memories (and summaries when deleting all)."""
        conds: list[Any] = [CustomerMemoryRecord.user_id == user_id]
        if memory_id is not None:
            conds.append(CustomerMemoryRecord.id == memory_id)
        del_mem = await self._session.execute(delete(CustomerMemoryRecord).where(*conds))
        mem_count = int(getattr(del_mem, "rowcount", 0) or 0)

        sum_count = 0
        if memory_id is None:
            del_sum = await self._session.execute(
                delete(ConversationSummaryRecord).where(
                    ConversationSummaryRecord.user_id == user_id
                )
            )
            sum_count = int(getattr(del_sum, "rowcount", 0) or 0)
        await self._session.flush()
        return mem_count, sum_count
