"""Business logic for payment intent creation, authorization, capture, and cancellation."""

import hashlib
import json
import uuid
from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    BadRequestError,
    ConflictError,
    NotFoundError,
    ServiceUnavailableError,
)
from app.core.logging import get_logger
from app.modules.orders.models import OrderStatus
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
    ProviderPaymentResult,
    ProviderRejectedError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)
from app.modules.payments.repository import PaymentRepository
from app.modules.payments.schemas import (
    PaymentIntentCreateRequest,
    PaymentListResponse,
    PaymentResponse,
    PaymentTransactionResponse,
)
from app.modules.payments.transitions import validate_payment_transition

logger = get_logger(__name__)


def compute_payment_fingerprint(payload: PaymentIntentCreateRequest) -> str:
    """Compute a deterministic SHA-256 fingerprint for payment intent idempotency."""
    canonical = {
        "order_id": str(payload.order_id),
        "payment_method_type": payload.payment_method_type.strip().lower(),
    }
    encoded = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class PaymentService:
    """Provider-independent payment lifecycle orchestrator."""

    def __init__(self, session: AsyncSession, provider: PaymentProvider) -> None:
        self._session = session
        self._provider = provider
        self._payments = PaymentRepository(session)
        self._orders = OrderRepository(session)

    async def create_payment_intent(
        self,
        *,
        user_id: uuid.UUID,
        payload: PaymentIntentCreateRequest,
    ) -> tuple[PaymentResponse, bool]:
        """Create a payment intent for an eligible customer order."""
        fingerprint = compute_payment_fingerprint(payload)
        existing = await self._payments.get_by_idempotency_key(
            user_id,
            self._provider.provider_name,
            payload.idempotency_key,
            for_update=True,
        )
        if existing is not None:
            if existing.request_fingerprint != fingerprint:
                raise ConflictError(
                    "Idempotency key was already used with a different payment payload."
                )
            return PaymentResponse.model_validate(existing), False

        order = await self._orders.get_by_id_for_user(
            payload.order_id,
            user_id,
            for_update=True,
        )
        if order is None:
            raise NotFoundError("Order not found.")

        if order.status == OrderStatus.CANCELLED:
            raise ConflictError("Cancelled orders cannot be paid.")
        if order.payment_status == OrderPaymentStatus.PAID or (
            await self._payments.has_successful_payment_for_order(order.id)
        ):
            raise ConflictError("Order has already been paid.")

        amount = order.total_amount
        currency = order.currency.upper()
        method_type = payload.payment_method_type.strip().lower()

        try:
            provider_result = await self._provider.create_payment_intent(
                order_id=order.id,
                order_number=order.order_number,
                amount=amount,
                currency=currency,
                idempotency_key=payload.idempotency_key,
                payment_method_type=method_type,
            )
        except (ProviderTimeoutError, ProviderUnavailableError) as exc:
            raise ServiceUnavailableError(
                "Payment provider is temporarily unavailable. Please retry."
            ) from exc
        except ProviderRejectedError as exc:
            raise BadRequestError(str(exc)) from exc

        payment = Payment(
            order_id=order.id,
            user_id=user_id,
            provider=self._provider.provider_name,
            provider_payment_id=provider_result.provider_payment_id,
            provider_order_id=provider_result.provider_order_id,
            idempotency_key=payload.idempotency_key,
            request_fingerprint=fingerprint,
            amount=amount,
            currency=currency,
            status=provider_result.status.value,
            payment_method_type=method_type,
            client_token=provider_result.client_token,
        )
        payment.transactions.append(
            PaymentTransaction(
                provider_transaction_id=provider_result.provider_transaction_id,
                transaction_type=PaymentTransactionType.PAYMENT_INTENT_CREATED,
                amount=amount,
                currency=currency,
                status=provider_result.status.value,
                provider_response_reference=provider_result.response_reference,
            )
        )

        try:
            async with self._session.begin_nested():
                await self._payments.add_payment(payment)
        except IntegrityError as exc:
            race_existing = await self._payments.get_by_idempotency_key(
                user_id,
                self._provider.provider_name,
                payload.idempotency_key,
            )
            if race_existing is not None:
                if race_existing.request_fingerprint != fingerprint:
                    raise ConflictError(
                        "Idempotency key was already used with a different payment payload."
                    ) from exc
                return PaymentResponse.model_validate(race_existing), False
            raise

        await self._session.commit()
        created = await self._payments.get_by_id(payment.id)
        if created is None:
            raise NotFoundError("Payment could not be loaded after creation.")
        logger.info(
            "payment.intent_created",
            payment_id=str(created.id),
            order_id=str(order.id),
            provider=created.provider,
            amount=str(created.amount),
            currency=created.currency,
        )
        return PaymentResponse.model_validate(created), True

    async def authorize_payment(
        self,
        *,
        payment_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> PaymentResponse:
        """Authorize a pending payment intent through the configured provider."""
        payment = await self._payments.get_by_id_for_user(
            payment_id,
            user_id,
            for_update=True,
        )
        if payment is None:
            raise NotFoundError("Payment not found.")
        if not payment.provider_payment_id:
            raise ConflictError("Payment does not have a provider reference.")

        validate_payment_transition(payment.status, PaymentStatus.AUTHORIZED)

        try:
            result = await self._provider.authorize_payment(
                provider_payment_id=payment.provider_payment_id,
                amount=payment.amount,
                currency=payment.currency,
            )
        except (ProviderTimeoutError, ProviderUnavailableError) as exc:
            raise ServiceUnavailableError(
                "Payment provider timed out during authorization. Please retry."
            ) from exc
        except ProviderRejectedError as exc:
            await self._record_failure(
                payment=payment,
                failure_code=exc.failure_code,
                failure_message=str(exc),
                response_reference=exc.response_reference,
            )
            await self._session.commit()
            raise BadRequestError(str(exc)) from exc

        now = datetime.now(UTC)
        payment.status = PaymentStatus.AUTHORIZED
        payment.authorized_at = now
        await self._payments.add_transaction(
            PaymentTransaction(
                payment_id=payment.id,
                provider_transaction_id=result.provider_transaction_id,
                transaction_type=PaymentTransactionType.AUTHORIZATION,
                amount=payment.amount,
                currency=payment.currency,
                status=PaymentStatus.AUTHORIZED,
                provider_response_reference=result.response_reference,
            )
        )
        order = await self._orders.get_by_id(payment.order_id, for_update=True)
        if order is not None and order.payment_status == OrderPaymentStatus.PENDING:
            order.payment_status = OrderPaymentStatus.AUTHORIZED
            await self._orders.save(order)
        await self._payments.save(payment)
        await self._session.commit()

        reloaded = await self._payments.get_by_id(payment.id)
        if reloaded is None:
            raise NotFoundError("Payment not found after authorization.")
        return PaymentResponse.model_validate(reloaded)

    async def capture_payment(
        self,
        *,
        payment_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> PaymentResponse:
        """Capture an authorized payment, verifying uncertain outcomes with provider retrieval."""
        payment = await self._payments.get_by_id_for_user(
            payment_id,
            user_id,
            for_update=True,
        )
        if payment is None:
            raise NotFoundError("Payment not found.")
        if not payment.provider_payment_id:
            raise ConflictError("Payment does not have a provider reference.")
        if payment.status == PaymentStatus.CAPTURED:
            raise ConflictError("Payment has already been captured.")
        if payment.status != PaymentStatus.AUTHORIZED:
            raise ConflictError(
                f"Only authorized payments can be captured (current status: '{payment.status}')."
            )

        validate_payment_transition(payment.status, PaymentStatus.CAPTURED)

        result: ProviderPaymentResult
        try:
            result = await self._provider.capture_payment(
                provider_payment_id=payment.provider_payment_id,
                amount=payment.amount,
                currency=payment.currency,
            )
        except (ProviderTimeoutError, ProviderUnavailableError) as exc:
            # Never retry capture blindly on uncertain timeout: retrieve provider state first.
            try:
                retrieved = await self._provider.retrieve_payment(
                    provider_payment_id=payment.provider_payment_id
                )
            except (ProviderTimeoutError, ProviderUnavailableError) as retrieve_exc:
                raise ServiceUnavailableError(
                    "Payment provider unavailable during capture verification."
                ) from retrieve_exc
            if retrieved.status != PaymentStatus.CAPTURED:
                raise ServiceUnavailableError(
                    "Payment capture outcome is uncertain; provider has not confirmed capture."
                ) from exc
            result = retrieved
        except ProviderRejectedError as exc:
            await self._record_failure(
                payment=payment,
                failure_code=exc.failure_code,
                failure_message=str(exc),
                response_reference=exc.response_reference,
            )
            await self._session.commit()
            raise BadRequestError(str(exc)) from exc

        if result.amount != payment.amount or result.currency.upper() != payment.currency.upper():
            raise ConflictError("Captured amount or currency does not match payment record.")

        await self._apply_capture_locked(payment=payment, result=result)
        await self._session.commit()

        reloaded = await self._payments.get_by_id(payment.id)
        if reloaded is None:
            raise NotFoundError("Payment not found after capture.")
        return PaymentResponse.model_validate(reloaded)

    async def cancel_payment(
        self,
        *,
        payment_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> PaymentResponse:
        """Cancel an eligible pending or authorized payment."""
        payment = await self._payments.get_by_id_for_user(
            payment_id,
            user_id,
            for_update=True,
        )
        if payment is None:
            raise NotFoundError("Payment not found.")
        if not payment.provider_payment_id:
            raise ConflictError("Payment does not have a provider reference.")

        validate_payment_transition(payment.status, PaymentStatus.CANCELLED)

        try:
            result = await self._provider.cancel_authorization(
                provider_payment_id=payment.provider_payment_id
            )
        except (ProviderTimeoutError, ProviderUnavailableError) as exc:
            raise ServiceUnavailableError(
                "Payment provider unavailable during cancellation."
            ) from exc
        except ProviderRejectedError as exc:
            raise BadRequestError(str(exc)) from exc

        payment.status = PaymentStatus.CANCELLED
        await self._payments.add_transaction(
            PaymentTransaction(
                payment_id=payment.id,
                provider_transaction_id=result.provider_transaction_id,
                transaction_type=PaymentTransactionType.CANCELLATION,
                amount=payment.amount,
                currency=payment.currency,
                status=PaymentStatus.CANCELLED,
                provider_response_reference=result.response_reference,
            )
        )
        await self._payments.save(payment)
        await self._session.commit()

        reloaded = await self._payments.get_by_id(payment.id)
        if reloaded is None:
            raise NotFoundError("Payment not found after cancellation.")
        return PaymentResponse.model_validate(reloaded)

    async def get_customer_payment(
        self,
        *,
        payment_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> PaymentResponse:
        """Fetch a payment owned by the authenticated customer."""
        payment = await self._payments.get_by_id_for_user(payment_id, user_id)
        if payment is None:
            raise NotFoundError("Payment not found.")
        return PaymentResponse.model_validate(payment)

    async def list_customer_order_payments(
        self,
        *,
        order_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> list[PaymentResponse]:
        """List payment attempts for an order owned by the authenticated customer."""
        order = await self._orders.get_by_id_for_user(order_id, user_id)
        if order is None:
            raise NotFoundError("Order not found.")
        payments = await self._payments.list_for_order(order_id, user_id=user_id)
        return [PaymentResponse.model_validate(p) for p in payments]

    async def list_admin_payments(
        self,
        *,
        order_id: uuid.UUID | None = None,
        user_id: uuid.UUID | None = None,
        status: PaymentStatus | None = None,
        provider: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> PaymentListResponse:
        """List paginated payment records for administrators/support."""
        items, total = await self._payments.list_admin(
            order_id=order_id,
            user_id=user_id,
            status=status.value if status is not None else None,
            provider=provider.strip().lower() if provider else None,
            limit=limit,
            offset=offset,
        )
        return PaymentListResponse(
            items=[PaymentResponse.model_validate(p) for p in items],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def get_admin_payment(self, *, payment_id: uuid.UUID) -> PaymentResponse:
        """Fetch payment details for administrators/support."""
        payment = await self._payments.get_by_id(payment_id)
        if payment is None:
            raise NotFoundError("Payment not found.")
        return PaymentResponse.model_validate(payment)

    async def list_admin_payment_transactions(
        self,
        *,
        payment_id: uuid.UUID,
    ) -> list[PaymentTransactionResponse]:
        """List immutable payment transaction history for administrators/support."""
        payment = await self._payments.get_by_id(payment_id)
        if payment is None:
            raise NotFoundError("Payment not found.")
        txs = await self._payments.list_transactions(payment_id)
        return [PaymentTransactionResponse.model_validate(tx) for tx in txs]

    async def _apply_capture_locked(
        self,
        *,
        payment: Payment,
        result: ProviderPaymentResult,
    ) -> None:
        now = datetime.now(UTC)
        payment.status = PaymentStatus.CAPTURED
        payment.captured_at = now
        await self._payments.add_transaction(
            PaymentTransaction(
                payment_id=payment.id,
                provider_transaction_id=result.provider_transaction_id,
                transaction_type=PaymentTransactionType.CAPTURE,
                amount=payment.amount,
                currency=payment.currency,
                status=PaymentStatus.CAPTURED,
                provider_response_reference=result.response_reference,
            )
        )
        order = await self._orders.get_by_id(payment.order_id, for_update=True)
        if order is not None:
            order.payment_status = OrderPaymentStatus.PAID
            await self._orders.save(order)
        await self._payments.save(payment)

    async def _record_failure(
        self,
        *,
        payment: Payment,
        failure_code: str,
        failure_message: str,
        response_reference: str | None,
    ) -> None:
        now = datetime.now(UTC)
        payment.status = PaymentStatus.FAILED
        payment.failure_code = failure_code
        payment.failure_message = failure_message
        payment.failed_at = now
        await self._payments.add_transaction(
            PaymentTransaction(
                payment_id=payment.id,
                provider_transaction_id=None,
                transaction_type=PaymentTransactionType.FAILURE,
                amount=payment.amount,
                currency=payment.currency,
                status=PaymentStatus.FAILED,
                provider_response_reference=response_reference,
                failure_code=failure_code,
            )
        )
        order = await self._orders.get_by_id(payment.order_id, for_update=True)
        if order is not None and order.payment_status != OrderPaymentStatus.PAID:
            order.payment_status = OrderPaymentStatus.FAILED
            await self._orders.save(order)
        await self._payments.save(payment)
