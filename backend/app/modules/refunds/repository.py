"""Async repository for refunds and append-only refund transactions."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.refunds.models import Refund, RefundStatus, RefundTransaction


class RefundRepository:
    """Database access layer for Refund and RefundTransaction entities."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(
        self,
        refund_id: uuid.UUID,
        *,
        for_update: bool = False,
    ) -> Refund | None:
        """Fetch a refund by ID with its transaction history."""
        stmt = (
            select(Refund)
            .options(selectinload(Refund.transactions))
            .where(Refund.id == refund_id)
        )
        if for_update:
            stmt = stmt.with_for_update()
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_by_id_for_user(
        self,
        refund_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> Refund | None:
        """Fetch a refund owned by a specific customer."""
        stmt = (
            select(Refund)
            .options(selectinload(Refund.transactions))
            .where(Refund.id == refund_id, Refund.user_id == user_id)
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_by_provider_refund_id(
        self,
        provider: str,
        provider_refund_id: str,
        *,
        for_update: bool = False,
    ) -> Refund | None:
        """Fetch a refund by (provider, provider_refund_id)."""
        stmt = (
            select(Refund)
            .options(selectinload(Refund.transactions))
            .where(
                Refund.provider == provider,
                Refund.provider_refund_id == provider_refund_id,
            )
        )
        if for_update:
            stmt = stmt.with_for_update()
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_by_idempotency_key(
        self,
        order_id: uuid.UUID,
        provider: str,
        idempotency_key: str,
        *,
        for_update: bool = False,
    ) -> Refund | None:
        """Fetch a refund by (order_id, provider, idempotency_key)."""
        stmt = (
            select(Refund)
            .options(selectinload(Refund.transactions))
            .where(
                Refund.order_id == order_id,
                Refund.provider == provider,
                Refund.idempotency_key == idempotency_key,
            )
        )
        if for_update:
            stmt = stmt.with_for_update()
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def sum_committed_refunds_for_payment(self, payment_id: uuid.UUID) -> Decimal:
        """Sum succeeded, pending, and processing refund amounts for a payment."""
        stmt = select(func.coalesce(func.sum(Refund.amount), Decimal("0.00"))).where(
            Refund.payment_id == payment_id,
            Refund.status.in_(
                [
                    RefundStatus.PENDING,
                    RefundStatus.PROCESSING,
                    RefundStatus.SUCCEEDED,
                ]
            ),
        )
        return Decimal((await self._session.execute(stmt)).scalar_one())

    async def has_committed_refund_for_return(self, return_request_id: uuid.UUID) -> bool:
        """Return True if a non-failed/non-cancelled refund already exists for this return."""
        stmt = (
            select(func.count())
            .select_from(Refund)
            .where(
                Refund.return_request_id == return_request_id,
                Refund.status.in_(
                    [
                        RefundStatus.PENDING,
                        RefundStatus.PROCESSING,
                        RefundStatus.SUCCEEDED,
                    ]
                ),
            )
        )
        return int((await self._session.execute(stmt)).scalar_one()) > 0

    async def list_for_user(
        self,
        user_id: uuid.UUID,
        *,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[Refund], int]:
        """List paginated refunds belonging to a customer."""
        total_stmt = select(func.count()).select_from(Refund).where(Refund.user_id == user_id)
        total = int((await self._session.execute(total_stmt)).scalar_one())

        stmt = (
            select(Refund)
            .options(selectinload(Refund.transactions))
            .where(Refund.user_id == user_id)
            .order_by(Refund.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        items = list((await self._session.execute(stmt)).scalars().unique().all())
        return items, total

    async def list_admin(
        self,
        *,
        order_id: uuid.UUID | None = None,
        status: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[Refund], int]:
        """List paginated refunds for authorized staff."""
        conditions: list[Any] = []
        if order_id is not None:
            conditions.append(Refund.order_id == order_id)
        if status is not None:
            conditions.append(Refund.status == status)

        total_stmt = select(func.count()).select_from(Refund).where(*conditions)
        total = int((await self._session.execute(total_stmt)).scalar_one())

        stmt = (
            select(Refund)
            .options(selectinload(Refund.transactions))
            .where(*conditions)
            .order_by(Refund.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        items = list((await self._session.execute(stmt)).scalars().unique().all())
        return items, total

    async def list_transactions(self, refund_id: uuid.UUID) -> list[RefundTransaction]:
        """List append-only transactions for a refund."""
        stmt = (
            select(RefundTransaction)
            .where(RefundTransaction.refund_id == refund_id)
            .order_by(RefundTransaction.created_at.asc())
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def list_stuck_refunds(
        self,
        cutoff: datetime,
        *,
        limit: int = 100,
    ) -> list[Refund]:
        """Find pending/processing refunds older than cutoff for reconciliation."""
        stmt = (
            select(Refund)
            .where(
                Refund.status.in_([RefundStatus.PENDING, RefundStatus.PROCESSING]),
                Refund.updated_at < cutoff,
            )
            .order_by(Refund.updated_at.asc())
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def add_refund(self, refund: Refund) -> Refund:
        """Persist a new Refund with its initial transaction."""
        self._session.add(refund)
        await self._session.flush()
        return refund

    async def add_transaction(self, tx: RefundTransaction) -> RefundTransaction:
        """Append an immutable RefundTransaction."""
        self._session.add(tx)
        await self._session.flush()
        return tx

    async def save(self, refund: Refund) -> Refund:
        """Flush and refresh a Refund."""
        self._session.add(refund)
        await self._session.flush()
        await self._session.refresh(refund)
        return refund
