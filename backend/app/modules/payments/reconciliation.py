"""Non-destructive payment reconciliation report service."""

from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.payments.models import PaymentStatus
from app.modules.payments.providers.base import PaymentProvider, ProviderError
from app.modules.payments.repository import PaymentRepository
from app.modules.payments.schemas import (
    ReconciliationMismatchItem,
    ReconciliationReportResponse,
)


class PaymentReconciliationService:
    """Identifies local vs provider payment discrepancies without destructive mutations."""

    def __init__(self, session: AsyncSession, provider: PaymentProvider) -> None:
        self._payments = PaymentRepository(session)
        self._provider = provider

    async def generate_report(
        self,
        *,
        stale_pending_minutes: int = 30,
        batch_limit: int = 200,
    ) -> ReconciliationReportResponse:
        """Compare local pending/captured payments against provider state."""
        now = datetime.now(UTC)
        stale_cutoff = now - timedelta(minutes=stale_pending_minutes)

        pending_payments = await self._payments.list_pending_payments(limit=batch_limit)
        stale_pending_count = sum(1 for p in pending_payments if p.created_at < stale_cutoff)
        provider_captured_local_pending: list[ReconciliationMismatchItem] = []

        for payment in pending_payments:
            if payment.provider != self._provider.provider_name or not payment.provider_payment_id:
                continue
            try:
                remote = await self._provider.retrieve_payment(
                    provider_payment_id=payment.provider_payment_id
                )
            except ProviderError:
                continue
            if remote.status == PaymentStatus.CAPTURED:
                provider_captured_local_pending.append(
                    ReconciliationMismatchItem(
                        category="provider_captured_local_pending",
                        payment_id=payment.id,
                        order_id=payment.order_id,
                        provider=payment.provider,
                        provider_payment_id=payment.provider_payment_id,
                        local_status=payment.status,
                        provider_status=remote.status.value,
                        detail="Provider reports captured while local payment is pending.",
                    )
                )

        captured_payments = await self._payments.list_captured_payments(limit=batch_limit)
        local_captured_provider_failed: list[ReconciliationMismatchItem] = []
        for payment in captured_payments:
            if payment.provider != self._provider.provider_name or not payment.provider_payment_id:
                continue
            try:
                remote = await self._provider.retrieve_payment(
                    provider_payment_id=payment.provider_payment_id
                )
            except ProviderError:
                continue
            if remote.status in {PaymentStatus.FAILED, PaymentStatus.CANCELLED}:
                local_captured_provider_failed.append(
                    ReconciliationMismatchItem(
                        category="local_captured_provider_failed",
                        payment_id=payment.id,
                        order_id=payment.order_id,
                        provider=payment.provider,
                        provider_payment_id=payment.provider_payment_id,
                        local_status=payment.status,
                        provider_status=remote.status.value,
                        detail="Local payment is captured while provider reports failure/cancel.",
                    )
                )

        duplicates = await self._payments.find_duplicate_provider_payment_ids()
        unprocessed_webhooks = await self._payments.count_unprocessed_webhooks()

        total_discrepancies = (
            len(provider_captured_local_pending)
            + len(local_captured_provider_failed)
            + len(duplicates)
            + unprocessed_webhooks
            + stale_pending_count
        )

        return ReconciliationReportResponse(
            generated_at=now,
            provider_captured_local_pending=provider_captured_local_pending,
            local_captured_provider_failed=local_captured_provider_failed,
            duplicate_provider_payment_ids=duplicates,
            unprocessed_webhook_events=unprocessed_webhooks,
            stale_pending_payments=stale_pending_count,
            total_discrepancies=total_discrepancies,
        )
