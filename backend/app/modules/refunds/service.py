"""Business logic for issuing, reconciling, and auditing financial refunds."""

import hashlib
import json
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    BadRequestError,
    ConflictError,
    NotFoundError,
    ServiceUnavailableError,
)
from app.core.logging import get_logger
from app.modules.orders.models import PaymentStatus as OrderPaymentStatus
from app.modules.orders.repository import OrderRepository
from app.modules.payments.models import (
    Payment,
    PaymentStatus,
    PaymentTransaction,
    PaymentTransactionType,
)
from app.modules.payments.providers.base import (
    PaymentProvider,
    ProviderRejectedError,
    ProviderTimeoutError,
    ProviderUnavailableError,
    ProviderWebhookEvent,
)
from app.modules.payments.repository import PaymentRepository
from app.modules.refunds.calculator import calculate_return_refund
from app.modules.refunds.models import (
    Refund,
    RefundStatus,
    RefundTransaction,
    RefundTransactionType,
)
from app.modules.refunds.repository import RefundRepository
from app.modules.refunds.schemas import (
    RefundCreateForReturnRequest,
    RefundListResponse,
    RefundResponse,
    RefundTransactionResponse,
)
from app.modules.returns.models import ReturnStatus, ReturnStatusHistory
from app.modules.returns.repository import ReturnRepository

logger = get_logger(__name__)


def generate_refund_number() -> str:
    """Generate a unique human-readable refund identifier."""
    date_part = datetime.now(UTC).strftime("%Y%m%d")
    return f"RFD-{date_part}-{secrets.token_hex(4).upper()}"


def compute_refund_fingerprint(
    *,
    return_id: uuid.UUID,
    reason: str | None,
) -> str:
    """Compute SHA-256 fingerprint for idempotent refund requests."""
    encoded = json.dumps(
        {"return_id": str(return_id), "reason": reason or ""},
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class RefundService:
    """Transactional refund orchestrator integrated with ReturnService & PaymentProvider."""

    def __init__(self, session: AsyncSession, provider: PaymentProvider) -> None:
        self._session = session
        self._provider = provider
        self._refunds = RefundRepository(session)
        self._returns = ReturnRepository(session)
        self._orders = OrderRepository(session)
        self._payments = PaymentRepository(session)

    async def issue_refund_for_return(
        self,
        *,
        return_id: uuid.UUID,
        actor_id: uuid.UUID,
        payload: RefundCreateForReturnRequest,
    ) -> tuple[RefundResponse, bool]:
        """Issue an idempotent financial refund for an approved_for_refund return."""
        ret = await self._returns.get_by_id(return_id, for_update=True)
        if ret is None:
            raise NotFoundError("Return request not found.")

        fingerprint = compute_refund_fingerprint(return_id=return_id, reason=payload.reason)
        existing = await self._refunds.get_by_idempotency_key(
            ret.order_id,
            self._provider.provider_name,
            payload.idempotency_key,
            for_update=True,
        )
        if existing is not None:
            if existing.request_fingerprint != fingerprint:
                raise ConflictError(
                    "Idempotency key was already used with a different refund payload."
                )
            return RefundResponse.model_validate(existing), False

        if ret.status != ReturnStatus.APPROVED_FOR_REFUND:
            raise ConflictError(
                f"Return request must be in 'approved_for_refund' status "
                f"(current: '{ret.status}')."
            )
        if await self._refunds.has_committed_refund_for_return(ret.id):
            raise ConflictError("A refund has already been initiated for this return request.")

        order = await self._orders.get_by_id(ret.order_id, for_update=True)
        if order is None:
            raise NotFoundError("Associated order not found.")

        order_payments = await self._payments.list_for_order(order.id)
        captured_payment: Payment | None = None
        for p in order_payments:
            if p.status in {
                PaymentStatus.CAPTURED,
                PaymentStatus.PARTIALLY_REFUNDED,
            }:
                captured_payment = await self._payments.get_by_id(p.id, for_update=True)
                break

        if captured_payment is None or not captured_payment.provider_payment_id:
            raise ConflictError("Order does not have a captured payment eligible for refund.")

        prior_refunded = await self._refunds.sum_committed_refunds_for_payment(captured_payment.id)
        policy = await self._returns.get_active_policy("default")
        calc = calculate_return_refund(
            order=order,
            payment=captured_payment,
            return_request=ret,
            prior_refunded_amount=prior_refunded,
            policy=policy,
        )

        reason = payload.reason or f"Refund for return {ret.return_number}"
        refund = Refund(
            refund_number=generate_refund_number(),
            order_id=order.id,
            payment_id=captured_payment.id,
            return_request_id=ret.id,
            user_id=ret.user_id,
            provider=self._provider.provider_name,
            idempotency_key=payload.idempotency_key,
            request_fingerprint=fingerprint,
            amount=calc.refundable_amount,
            currency=calc.currency,
            status=RefundStatus.PENDING,
            reason=reason,
        )
        refund.transactions.append(
            RefundTransaction(
                transaction_type=RefundTransactionType.REFUND_REQUESTED,
                amount=calc.refundable_amount,
                currency=calc.currency,
                status=RefundStatus.PENDING,
                provider_reference=None,
            )
        )

        try:
            async with self._session.begin_nested():
                await self._refunds.add_refund(refund)
        except IntegrityError as exc:
            race = await self._refunds.get_by_idempotency_key(
                order.id,
                self._provider.provider_name,
                payload.idempotency_key,
            )
            if race is not None:
                if race.request_fingerprint != fingerprint:
                    raise ConflictError(
                        "Idempotency key was already used with a different refund payload."
                    ) from exc
                return RefundResponse.model_validate(race), False
            raise

        try:
            provider_res = await self._provider.create_refund(
                provider_payment_id=captured_payment.provider_payment_id,
                amount=calc.refundable_amount,
                currency=calc.currency,
                idempotency_key=payload.idempotency_key,
                reason=reason,
            )
        except (ProviderTimeoutError, ProviderUnavailableError) as exc:
            refund.status = RefundStatus.PROCESSING
            await self._refunds.save(refund)
            await self._session.commit()
            raise ServiceUnavailableError(
                "Payment provider timed out during refund; refund is marked processing "
                "for reconciliation."
            ) from exc
        except ProviderRejectedError as exc:
            refund.status = RefundStatus.FAILED
            refund.failure_code = exc.failure_code
            refund.failure_message = str(exc)
            await self._refunds.add_transaction(
                RefundTransaction(
                    refund_id=refund.id,
                    transaction_type=RefundTransactionType.REFUND_FAILED,
                    amount=refund.amount,
                    currency=refund.currency,
                    status=RefundStatus.FAILED,
                    provider_reference=exc.response_reference,
                )
            )
            await self._refunds.save(refund)
            await self._session.commit()
            raise BadRequestError(str(exc)) from exc

        refund.provider_refund_id = provider_res.provider_refund_id
        if provider_res.status == RefundStatus.SUCCEEDED:
            await self._finalize_refund_success(
                refund=refund,
                payment=captured_payment,
                order_id=order.id,
                ret_id=ret.id,
                actor_id=actor_id,
                provider_tx_id=provider_res.provider_transaction_id,
                provider_ref=provider_res.response_reference,
            )
        else:
            refund.status = provider_res.status
            await self._refunds.add_transaction(
                RefundTransaction(
                    refund_id=refund.id,
                    provider_transaction_id=provider_res.provider_transaction_id,
                    transaction_type=RefundTransactionType.REFUND_PROCESSING,
                    amount=refund.amount,
                    currency=refund.currency,
                    status=provider_res.status,
                    provider_reference=provider_res.response_reference,
                )
            )
            await self._refunds.save(refund)

        await self._session.commit()
        reloaded = await self._refunds.get_by_id(refund.id)
        if reloaded is None:
            raise NotFoundError("Refund not found after creation.")
        logger.info(
            "refund.issued",
            refund_id=str(reloaded.id),
            refund_number=reloaded.refund_number,
            amount=str(reloaded.amount),
            status=reloaded.status,
        )
        return RefundResponse.model_validate(reloaded), True

    async def _finalize_refund_success(
        self,
        *,
        refund: Refund,
        payment: Payment,
        order_id: uuid.UUID,
        ret_id: uuid.UUID | None,
        actor_id: uuid.UUID | None,
        provider_tx_id: str | None,
        provider_ref: str | None,
    ) -> None:
        now = datetime.now(UTC)
        refund.status = RefundStatus.SUCCEEDED
        refund.processed_at = now
        await self._refunds.add_transaction(
            RefundTransaction(
                refund_id=refund.id,
                provider_transaction_id=provider_tx_id,
                transaction_type=RefundTransactionType.REFUND_SUCCEEDED,
                amount=refund.amount,
                currency=refund.currency,
                status=RefundStatus.SUCCEEDED,
                provider_reference=provider_ref,
            )
        )
        await self._refunds.save(refund)

        payment.refunded_amount = min(payment.amount, payment.refunded_amount + refund.amount)
        is_full_refund = payment.refunded_amount >= payment.amount
        payment.status = (
            PaymentStatus.REFUNDED if is_full_refund else PaymentStatus.PARTIALLY_REFUNDED
        )
        await self._payments.add_transaction(
            PaymentTransaction(
                payment_id=payment.id,
                provider_transaction_id=provider_tx_id,
                transaction_type=PaymentTransactionType.REFUND,
                amount=refund.amount,
                currency=refund.currency,
                status=payment.status,
                provider_response_reference=provider_ref,
            )
        )
        await self._payments.save(payment)

        # Update Order.payment_status without changing Order.status to cancelled.
        order = await self._orders.get_by_id(order_id, for_update=True)
        if order is not None:
            order.payment_status = (
                OrderPaymentStatus.REFUNDED
                if is_full_refund
                else OrderPaymentStatus.PARTIALLY_REFUNDED
            )
            order.refund_required = False
            await self._orders.save(order)

        if ret_id is not None:
            ret = await self._returns.get_by_id(ret_id, for_update=True)
            if ret is not None and ret.status == ReturnStatus.APPROVED_FOR_REFUND:
                prev = ret.status
                ret.status = ReturnStatus.COMPLETED
                ret.completed_at = now
                await self._returns.add_status_history(
                    ReturnStatusHistory(
                        return_request_id=ret.id,
                        previous_status=prev,
                        new_status=ReturnStatus.COMPLETED,
                        reason=f"Refund {refund.refund_number} succeeded",
                        changed_by=actor_id,
                    )
                )
                await self._returns.save(ret)

    async def apply_refund_webhook_event(self, event: ProviderWebhookEvent) -> str | None:
        """Apply a verified refund.* webhook event idempotently."""
        if not event.provider_refund_id:
            return "Refund webhook event missing provider_refund_id."

        refund = await self._refunds.get_by_provider_refund_id(
            event.provider,
            event.provider_refund_id,
            for_update=True,
        )
        if refund is None:
            return "No local refund matches provider_refund_id."

        if refund.status == RefundStatus.SUCCEEDED:
            return None

        target = event.refund_status or RefundStatus.PROCESSING
        if target == RefundStatus.SUCCEEDED:
            payment = await self._payments.get_by_id(refund.payment_id, for_update=True)
            if payment is None:
                return "Associated payment not found."
            await self._finalize_refund_success(
                refund=refund,
                payment=payment,
                order_id=refund.order_id,
                ret_id=refund.return_request_id,
                actor_id=None,
                provider_tx_id=event.provider_transaction_id,
                provider_ref=f"webhook:{event.provider_event_id}",
            )
        elif target == RefundStatus.FAILED:
            refund.status = RefundStatus.FAILED
            refund.failure_code = event.failure_code
            refund.failure_message = event.failure_message
            await self._refunds.add_transaction(
                RefundTransaction(
                    refund_id=refund.id,
                    provider_transaction_id=event.provider_transaction_id,
                    transaction_type=RefundTransactionType.REFUND_FAILED,
                    amount=refund.amount,
                    currency=refund.currency,
                    status=RefundStatus.FAILED,
                    provider_reference=f"webhook:{event.provider_event_id}",
                )
            )
            await self._refunds.save(refund)
        return None

    async def list_customer_refunds(
        self,
        *,
        user_id: uuid.UUID,
        limit: int = 20,
        offset: int = 0,
    ) -> RefundListResponse:
        """List paginated refunds belonging to a customer."""
        items, total = await self._refunds.list_for_user(user_id, limit=limit, offset=offset)
        return RefundListResponse(
            items=[RefundResponse.model_validate(r) for r in items],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def get_customer_refund(
        self,
        *,
        refund_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> RefundResponse:
        """Retrieve a refund owned by the authenticated customer."""
        refund = await self._refunds.get_by_id_for_user(refund_id, user_id)
        if refund is None:
            raise NotFoundError("Refund not found.")
        return RefundResponse.model_validate(refund)

    async def list_admin_refunds(
        self,
        *,
        order_id: uuid.UUID | None = None,
        status: RefundStatus | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> RefundListResponse:
        """List paginated refunds for authorized staff."""
        items, total = await self._refunds.list_admin(
            order_id=order_id,
            status=status.value if status is not None else None,
            limit=limit,
            offset=offset,
        )
        return RefundListResponse(
            items=[RefundResponse.model_validate(r) for r in items],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def get_admin_refund(self, *, refund_id: uuid.UUID) -> RefundResponse:
        """Retrieve full refund details for authorized staff."""
        refund = await self._refunds.get_by_id(refund_id)
        if refund is None:
            raise NotFoundError("Refund not found.")
        return RefundResponse.model_validate(refund)

    async def list_admin_refund_transactions(
        self,
        *,
        refund_id: uuid.UUID,
    ) -> list[RefundTransactionResponse]:
        """List append-only financial transactions for a refund."""
        refund = await self._refunds.get_by_id(refund_id)
        if refund is None:
            raise NotFoundError("Refund not found.")
        txs = await self._refunds.list_transactions(refund_id)
        return [RefundTransactionResponse.model_validate(tx) for tx in txs]

    async def reconcile_stuck_refunds(
        self,
        *,
        stale_minutes: int = 30,
        batch_size: int = 100,
    ) -> int:
        """Reconcile pending/processing refunds against the payment provider."""
        cutoff = datetime.now(UTC) - timedelta(minutes=stale_minutes)
        stuck = await self._refunds.list_stuck_refunds(cutoff, limit=batch_size)
        reconciled = 0
        for refund in stuck:
            if not refund.provider_refund_id:
                continue
            remote = await self._provider.retrieve_refund(
                provider_refund_id=refund.provider_refund_id
            )
            if remote.status == RefundStatus.SUCCEEDED:
                payment = await self._payments.get_by_id(refund.payment_id, for_update=True)
                if payment is not None:
                    await self._finalize_refund_success(
                        refund=refund,
                        payment=payment,
                        order_id=refund.order_id,
                        ret_id=refund.return_request_id,
                        actor_id=None,
                        provider_tx_id=remote.provider_transaction_id,
                        provider_ref=remote.response_reference,
                    )
                    reconciled += 1
        if reconciled:
            await self._session.commit()
        return reconciled
