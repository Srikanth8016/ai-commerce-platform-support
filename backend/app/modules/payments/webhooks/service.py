"""Idempotent webhook signature verification and state-machine processing."""

import hashlib
from collections.abc import Mapping
from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    BadRequestError,
    ConflictError,
    ServiceUnavailableError,
    UnauthorizedError,
)
from app.core.logging import get_logger
from app.modules.orders.models import PaymentStatus as OrderPaymentStatus
from app.modules.orders.repository import OrderRepository
from app.modules.payments.models import (
    Payment,
    PaymentStatus,
    PaymentTransaction,
    PaymentTransactionType,
    WebhookEvent,
    WebhookProcessingStatus,
)
from app.modules.payments.providers.base import (
    PaymentProvider,
    ProviderTimeoutError,
    ProviderUnavailableError,
    ProviderWebhookEvent,
    WebhookPayloadError,
    WebhookSignatureError,
)
from app.modules.payments.repository import PaymentRepository
from app.modules.payments.schemas import WebhookAckResponse
from app.modules.payments.transitions import (
    is_successful_payment_status,
    validate_payment_transition,
)

logger = get_logger(__name__)

_STATUS_TO_TX_TYPE: dict[PaymentStatus, PaymentTransactionType] = {
    PaymentStatus.AUTHORIZED: PaymentTransactionType.AUTHORIZATION,
    PaymentStatus.CAPTURED: PaymentTransactionType.CAPTURE,
    PaymentStatus.CANCELLED: PaymentTransactionType.CANCELLATION,
    PaymentStatus.FAILED: PaymentTransactionType.FAILURE,
    PaymentStatus.PARTIALLY_REFUNDED: PaymentTransactionType.REFUND,
    PaymentStatus.REFUNDED: PaymentTransactionType.REFUND,
}


class WebhookService:
    """Handles provider webhook verification, deduplication, and payment updates."""

    def __init__(self, session: AsyncSession, provider: PaymentProvider) -> None:
        self._session = session
        self._provider = provider
        self._payments = PaymentRepository(session)
        self._orders = OrderRepository(session)

    async def process_webhook(
        self,
        *,
        raw_body: bytes,
        headers: Mapping[str, str],
    ) -> WebhookAckResponse:
        """Verify, deduplicate, and idempotently process an inbound provider webhook."""
        try:
            self._provider.verify_webhook_signature(raw_body=raw_body, headers=headers)
        except WebhookSignatureError as exc:
            logger.warning(
                "payment.webhook_signature_invalid",
                provider=self._provider.provider_name,
            )
            raise UnauthorizedError(str(exc)) from exc

        try:
            parsed = self._provider.parse_webhook_event(raw_body=raw_body)
        except WebhookPayloadError as exc:
            raise BadRequestError(str(exc)) from exc

        payload_hash = hashlib.sha256(raw_body).hexdigest()
        event_row = await self._payments.get_webhook_event(
            self._provider.provider_name,
            parsed.provider_event_id,
            for_update=True,
        )

        if event_row is not None:
            if event_row.processing_status in {
                WebhookProcessingStatus.PROCESSED,
                WebhookProcessingStatus.IGNORED,
            }:
                return WebhookAckResponse(
                    status="ok",
                    provider=self._provider.provider_name,
                    provider_event_id=parsed.provider_event_id,
                    processing_status=WebhookProcessingStatus(event_row.processing_status),
                )
        else:
            event_row = WebhookEvent(
                provider=self._provider.provider_name,
                provider_event_id=parsed.provider_event_id,
                event_type=parsed.event_type,
                payload_hash=payload_hash,
                sanitized_summary=parsed.sanitized_summary,
                processing_status=WebhookProcessingStatus.PROCESSING,
            )
            try:
                async with self._session.begin_nested():
                    await self._payments.add_webhook_event(event_row)
            except IntegrityError:
                existing = await self._payments.get_webhook_event(
                    self._provider.provider_name,
                    parsed.provider_event_id,
                    for_update=True,
                )
                if existing is not None:
                    return WebhookAckResponse(
                        status="ok",
                        provider=self._provider.provider_name,
                        provider_event_id=parsed.provider_event_id,
                        processing_status=WebhookProcessingStatus(existing.processing_status),
                    )
                raise

        event_row.processing_status = WebhookProcessingStatus.PROCESSING
        event_row.error_message = None

        try:
            final_status, note = await self._apply_event_to_payment(parsed)
            event_row.processing_status = final_status
            event_row.processed_at = datetime.now(UTC)
            event_row.error_message = note
            await self._payments.save_webhook_event(event_row)
            await self._session.commit()
        except Exception as exc:
            await self._session.rollback()
            # Persist failed processing state cleanly in a fresh transaction for retries.
            retry_row = await self._payments.get_webhook_event(
                self._provider.provider_name,
                parsed.provider_event_id,
                for_update=True,
            )
            if retry_row is not None:
                retry_row.processing_status = WebhookProcessingStatus.FAILED
                retry_row.error_message = str(exc)[:500]
                await self._payments.save_webhook_event(retry_row)
                await self._session.commit()
            raise

        return WebhookAckResponse(
            status="ok",
            provider=self._provider.provider_name,
            provider_event_id=parsed.provider_event_id,
            processing_status=WebhookProcessingStatus(event_row.processing_status),
        )

    async def _apply_event_to_payment(
        self,
        event: ProviderWebhookEvent,
    ) -> tuple[WebhookProcessingStatus, str | None]:
        if event.event_type.startswith("refund."):
            from app.modules.refunds.service import RefundService

            note = await RefundService(self._session, self._provider).apply_refund_webhook_event(
                event
            )
            if note is not None:
                return WebhookProcessingStatus.IGNORED, note
            return WebhookProcessingStatus.PROCESSED, None

        payment = await self._payments.get_by_provider_payment_id(
            self._provider.provider_name,
            event.provider_payment_id,
            for_update=True,
        )
        if payment is None:
            return (
                WebhookProcessingStatus.IGNORED,
                "No local payment matches provider_payment_id.",
            )

        if payment.status == event.target_status:
            return WebhookProcessingStatus.PROCESSED, None

        if is_successful_payment_status(payment.status) and event.target_status in {
            PaymentStatus.CREATED,
            PaymentStatus.PENDING,
            PaymentStatus.REQUIRES_ACTION,
            PaymentStatus.AUTHORIZED,
            PaymentStatus.FAILED,
            PaymentStatus.CANCELLED,
        }:
            return (
                WebhookProcessingStatus.IGNORED,
                f"Stale '{event.target_status.value}' event ignored; "
                f"payment is already '{payment.status}'.",
            )

        try:
            target = validate_payment_transition(payment.status, event.target_status)
        except ConflictError as exc:
            return WebhookProcessingStatus.IGNORED, str(exc)

        if target == PaymentStatus.CAPTURED:
            await self._verify_provider_capture(payment=payment, event=event)

        now = datetime.now(UTC)
        payment.status = target.value
        if target == PaymentStatus.AUTHORIZED and payment.authorized_at is None:
            payment.authorized_at = now
        elif target == PaymentStatus.CAPTURED:
            payment.captured_at = now
        elif target == PaymentStatus.FAILED:
            payment.failed_at = now
            payment.failure_code = event.failure_code
            payment.failure_message = event.failure_message

        tx_type = _STATUS_TO_TX_TYPE.get(target)
        if tx_type is not None:
            await self._payments.add_transaction(
                PaymentTransaction(
                    payment_id=payment.id,
                    provider_transaction_id=event.provider_transaction_id,
                    transaction_type=tx_type,
                    amount=event.amount if event.amount is not None else payment.amount,
                    currency=(event.currency or payment.currency).upper(),
                    status=target.value,
                    provider_response_reference=f"webhook:{event.provider_event_id}",
                    failure_code=event.failure_code,
                )
            )

        await self._sync_order_payment_status(payment=payment, target=target)
        await self._payments.save(payment)
        return WebhookProcessingStatus.PROCESSED, None

    async def _verify_provider_capture(
        self,
        *,
        payment: Payment,
        event: ProviderWebhookEvent,
    ) -> None:
        if event.amount is not None and event.amount != payment.amount:
            raise ConflictError("Webhook captured amount does not match payment amount.")
        if event.currency is not None and event.currency.upper() != payment.currency.upper():
            raise ConflictError("Webhook currency does not match payment currency.")

        try:
            verified = await self._provider.retrieve_payment(
                provider_payment_id=event.provider_payment_id
            )
        except (ProviderTimeoutError, ProviderUnavailableError) as exc:
            raise ServiceUnavailableError(
                "Could not verify capture event with payment provider."
            ) from exc

        if verified.status != PaymentStatus.CAPTURED:
            raise ConflictError(
                f"Provider verification returned '{verified.status.value}' instead of 'captured'."
            )

    async def _sync_order_payment_status(
        self,
        *,
        payment: Payment,
        target: PaymentStatus,
    ) -> None:
        order = await self._orders.get_by_id(payment.order_id, for_update=True)
        if order is None:
            return
        if target == PaymentStatus.CAPTURED:
            order.payment_status = OrderPaymentStatus.PAID
        elif (
            target == PaymentStatus.AUTHORIZED
            and order.payment_status == OrderPaymentStatus.PENDING
        ):
            order.payment_status = OrderPaymentStatus.AUTHORIZED
        elif target == PaymentStatus.FAILED and order.payment_status != OrderPaymentStatus.PAID:
            order.payment_status = OrderPaymentStatus.FAILED
        elif target == PaymentStatus.PARTIALLY_REFUNDED:
            order.payment_status = OrderPaymentStatus.PARTIALLY_REFUNDED
        elif target == PaymentStatus.REFUNDED:
            order.payment_status = OrderPaymentStatus.REFUNDED
        await self._orders.save(order)
