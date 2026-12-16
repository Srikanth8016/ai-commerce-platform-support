"""Async repository for payments, payment transactions, webhook events, and reconciliation."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.payments.models import (
    Payment,
    PaymentStatus,
    PaymentTransaction,
    WebhookEvent,
    WebhookProcessingStatus,
)


class PaymentRepository:
    """Database access layer for payment records and webhook deduplication."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(
        self,
        payment_id: uuid.UUID,
        *,
        for_update: bool = False,
    ) -> Payment | None:
        """Fetch a payment by ID with its transaction history."""
        stmt = (
            select(Payment)
            .options(selectinload(Payment.transactions))
            .where(Payment.id == payment_id)
        )
        if for_update:
            stmt = stmt.with_for_update()
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_by_id_for_user(
        self,
        payment_id: uuid.UUID,
        user_id: uuid.UUID,
        *,
        for_update: bool = False,
    ) -> Payment | None:
        """Fetch a payment owned by a specific user."""
        stmt = (
            select(Payment)
            .options(selectinload(Payment.transactions))
            .where(Payment.id == payment_id, Payment.user_id == user_id)
        )
        if for_update:
            stmt = stmt.with_for_update()
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_by_provider_payment_id(
        self,
        provider: str,
        provider_payment_id: str,
        *,
        for_update: bool = False,
    ) -> Payment | None:
        """Fetch a payment by (provider, provider_payment_id)."""
        stmt = (
            select(Payment)
            .options(selectinload(Payment.transactions))
            .where(
                Payment.provider == provider,
                Payment.provider_payment_id == provider_payment_id,
            )
        )
        if for_update:
            stmt = stmt.with_for_update()
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_by_idempotency_key(
        self,
        user_id: uuid.UUID,
        provider: str,
        idempotency_key: str,
        *,
        for_update: bool = False,
    ) -> Payment | None:
        """Fetch a payment by (user_id, provider, idempotency_key)."""
        stmt = (
            select(Payment)
            .options(selectinload(Payment.transactions))
            .where(
                Payment.user_id == user_id,
                Payment.provider == provider,
                Payment.idempotency_key == idempotency_key,
            )
        )
        if for_update:
            stmt = stmt.with_for_update()
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def has_successful_payment_for_order(self, order_id: uuid.UUID) -> bool:
        """Return True if the order already has a captured or refunded payment."""
        stmt = (
            select(func.count())
            .select_from(Payment)
            .where(
                Payment.order_id == order_id,
                Payment.status.in_(
                    [
                        PaymentStatus.CAPTURED,
                        PaymentStatus.PARTIALLY_REFUNDED,
                        PaymentStatus.REFUNDED,
                    ]
                ),
            )
        )
        count = int((await self._session.execute(stmt)).scalar_one())
        return count > 0

    async def list_for_order(
        self,
        order_id: uuid.UUID,
        *,
        user_id: uuid.UUID | None = None,
    ) -> list[Payment]:
        """List all payment attempts for an order."""
        conditions: list[Any] = [Payment.order_id == order_id]
        if user_id is not None:
            conditions.append(Payment.user_id == user_id)
        stmt = (
            select(Payment)
            .options(selectinload(Payment.transactions))
            .where(*conditions)
            .order_by(Payment.created_at.desc())
        )
        return list((await self._session.execute(stmt)).scalars().unique().all())

    async def list_admin(
        self,
        *,
        order_id: uuid.UUID | None = None,
        user_id: uuid.UUID | None = None,
        status: str | None = None,
        provider: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[Payment], int]:
        """List paginated payment records for admins/support."""
        conditions: list[Any] = []
        if order_id is not None:
            conditions.append(Payment.order_id == order_id)
        if user_id is not None:
            conditions.append(Payment.user_id == user_id)
        if status is not None:
            conditions.append(Payment.status == status)
        if provider is not None:
            conditions.append(Payment.provider == provider)

        total_stmt = select(func.count()).select_from(Payment).where(*conditions)
        total = int((await self._session.execute(total_stmt)).scalar_one())

        stmt = (
            select(Payment)
            .options(selectinload(Payment.transactions))
            .where(*conditions)
            .order_by(Payment.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        items = list((await self._session.execute(stmt)).scalars().unique().all())
        return items, total

    async def list_transactions(self, payment_id: uuid.UUID) -> list[PaymentTransaction]:
        """List immutable transactions for a payment."""
        stmt = (
            select(PaymentTransaction)
            .where(PaymentTransaction.payment_id == payment_id)
            .order_by(PaymentTransaction.created_at.asc())
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def add_payment(self, payment: Payment) -> Payment:
        """Persist a new Payment record."""
        self._session.add(payment)
        await self._session.flush()
        return payment

    async def add_transaction(self, transaction: PaymentTransaction) -> PaymentTransaction:
        """Append an immutable PaymentTransaction record."""
        self._session.add(transaction)
        await self._session.flush()
        return transaction

    async def save(self, payment: Payment) -> Payment:
        """Flush and refresh an existing Payment record."""
        self._session.add(payment)
        await self._session.flush()
        await self._session.refresh(payment)
        return payment

    async def get_webhook_event(
        self,
        provider: str,
        provider_event_id: str,
        *,
        for_update: bool = False,
    ) -> WebhookEvent | None:
        """Fetch an inbound webhook event by (provider, provider_event_id)."""
        stmt = select(WebhookEvent).where(
            WebhookEvent.provider == provider,
            WebhookEvent.provider_event_id == provider_event_id,
        )
        if for_update:
            stmt = stmt.with_for_update()
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def add_webhook_event(self, event: WebhookEvent) -> WebhookEvent:
        """Persist a new WebhookEvent record."""
        self._session.add(event)
        await self._session.flush()
        return event

    async def save_webhook_event(self, event: WebhookEvent) -> WebhookEvent:
        """Flush and refresh a WebhookEvent record."""
        self._session.add(event)
        await self._session.flush()
        await self._session.refresh(event)
        return event

    async def list_pending_payments(
        self,
        *,
        older_than: datetime | None = None,
        limit: int = 200,
    ) -> list[Payment]:
        """List pending/requires_action payments for reconciliation."""
        conditions: list[Any] = [
            Payment.status.in_([PaymentStatus.PENDING, PaymentStatus.REQUIRES_ACTION])
        ]
        if older_than is not None:
            conditions.append(Payment.created_at < older_than)
        stmt = select(Payment).where(*conditions).order_by(Payment.created_at.asc()).limit(limit)
        return list((await self._session.execute(stmt)).scalars().all())

    async def list_captured_payments(self, *, limit: int = 200) -> list[Payment]:
        """List captured payments for reconciliation."""
        stmt = (
            select(Payment)
            .where(Payment.status == PaymentStatus.CAPTURED)
            .order_by(Payment.captured_at.desc())
            .limit(limit)
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def find_duplicate_provider_payment_ids(self) -> list[dict[str, Any]]:
        """Detect any duplicate (provider, provider_payment_id) references."""
        stmt = (
            select(
                Payment.provider,
                Payment.provider_payment_id,
                func.count(Payment.id),
            )
            .where(Payment.provider_payment_id.is_not(None))
            .group_by(Payment.provider, Payment.provider_payment_id)
            .having(func.count(Payment.id) > 1)
        )
        rows = (await self._session.execute(stmt)).all()
        return [
            {
                "provider": str(provider),
                "provider_payment_id": str(provider_payment_id),
                "count": int(count),
            }
            for provider, provider_payment_id, count in rows
        ]

    async def count_unprocessed_webhooks(self) -> int:
        """Count webhook events not yet in processed or ignored state."""
        stmt = (
            select(func.count())
            .select_from(WebhookEvent)
            .where(
                WebhookEvent.processing_status.in_(
                    [
                        WebhookProcessingStatus.RECEIVED,
                        WebhookProcessingStatus.PROCESSING,
                        WebhookProcessingStatus.FAILED,
                    ]
                )
            )
        )
        return int((await self._session.execute(stmt)).scalar_one())
