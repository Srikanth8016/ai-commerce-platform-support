"""Unit tests for payment state machine, config guards, webhook crypto, and service logic."""

import json
import time
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core.config import Settings
from app.core.exceptions import ConflictError, ServiceUnavailableError
from app.modules.orders.models import Order, OrderStatus
from app.modules.orders.models import PaymentStatus as OrderPaymentStatus
from app.modules.payments.models import Payment, PaymentStatus, PaymentTransaction
from app.modules.payments.providers.base import (
    ProviderPaymentResult,
    ProviderTimeoutError,
    WebhookPayloadError,
    WebhookSignatureError,
)
from app.modules.payments.providers.sandbox import SandboxPaymentProvider, sign_sandbox_webhook
from app.modules.payments.schemas import PaymentIntentCreateRequest
from app.modules.payments.service import PaymentService
from app.modules.payments.transitions import validate_payment_transition


def test_payment_state_machine_transitions() -> None:
    """Valid transitions succeed; invalid or terminal transitions raise ConflictError."""
    assert validate_payment_transition(PaymentStatus.CREATED, PaymentStatus.PENDING) == (
        PaymentStatus.PENDING
    )
    assert validate_payment_transition(PaymentStatus.PENDING, PaymentStatus.AUTHORIZED) == (
        PaymentStatus.AUTHORIZED
    )
    assert validate_payment_transition(PaymentStatus.AUTHORIZED, PaymentStatus.CAPTURED) == (
        PaymentStatus.CAPTURED
    )
    assert validate_payment_transition(
        PaymentStatus.CAPTURED, PaymentStatus.PARTIALLY_REFUNDED
    ) == PaymentStatus.PARTIALLY_REFUNDED
    assert validate_payment_transition(
        PaymentStatus.PARTIALLY_REFUNDED, PaymentStatus.REFUNDED
    ) == PaymentStatus.REFUNDED

    with pytest.raises(ConflictError):
        validate_payment_transition(PaymentStatus.CREATED, PaymentStatus.CAPTURED)
    with pytest.raises(ConflictError):
        validate_payment_transition(PaymentStatus.FAILED, PaymentStatus.CAPTURED)
    with pytest.raises(ConflictError):
        validate_payment_transition(PaymentStatus.CANCELLED, PaymentStatus.AUTHORIZED)
    with pytest.raises(ConflictError):
        validate_payment_transition(PaymentStatus.REFUNDED, PaymentStatus.CAPTURED)


def test_payment_config_rejects_unsafe_production_or_live_mismatch() -> None:
    """Production rejects sandbox payment environment; live rejects sandbox provider."""
    with pytest.raises(ValueError, match="PAYMENT_PROVIDER='sandbox'"):
        Settings(
            _env_file=None,  # type: ignore[call-arg]
            APP_ENV="staging",
            DATABASE_URL="postgresql+asyncpg://u:p@localhost:5432/db",
            REDIS_URL="redis://localhost:6379/0",
            CELERY_BROKER_URL="redis://localhost:6379/1",
            CELERY_RESULT_BACKEND="redis://localhost:6379/2",
            PAYMENT_PROVIDER="sandbox",
            PAYMENT_ENVIRONMENT="live",
        )

    with pytest.raises(ValueError, match="PAYMENT_ENVIRONMENT cannot be 'sandbox'"):
        Settings(
            _env_file=None,  # type: ignore[call-arg]
            APP_ENV="production",
            APP_DEBUG=False,
            SECRET_KEY="real-prod-secret-key-not-placeholder",
            DATABASE_URL="postgresql+asyncpg://u:realpass@localhost:5432/db",
            REDIS_URL="redis://localhost:6379/0",
            CELERY_BROKER_URL="redis://localhost:6379/1",
            CELERY_RESULT_BACKEND="redis://localhost:6379/2",
            PAYMENT_PROVIDER="sandbox",
            PAYMENT_ENVIRONMENT="sandbox",
        )


def test_sandbox_webhook_signature_and_replay_protection() -> None:
    """Sandbox provider verifies HMAC-SHA256 signatures and rejects stale/bad ones."""
    secret = "test-webhook-secret-123"
    provider = SandboxPaymentProvider(webhook_secret=secret)
    body = json.dumps(
        {
            "event_id": "evt_1",
            "event_type": "payment.captured",
            "provider_payment_id": "sbx_pay_abc",
            "amount": "99.99",
            "currency": "USD",
        }
    ).encode("utf-8")

    sig_header = sign_sandbox_webhook(body, secret)
    provider.verify_webhook_signature(raw_body=body, headers={"X-Sandbox-Signature": sig_header})
    parsed = provider.parse_webhook_event(raw_body=body)
    assert parsed.target_status == PaymentStatus.CAPTURED
    assert parsed.amount == Decimal("99.99")

    with pytest.raises(WebhookSignatureError):
        provider.verify_webhook_signature(
            raw_body=body,
            headers={"X-Sandbox-Signature": "t=123,v1=deadbeef"},
        )

    stale_sig = sign_sandbox_webhook(body, secret, timestamp=int(time.time()) - 1000)
    with pytest.raises(WebhookSignatureError, match="replay tolerance"):
        provider.verify_webhook_signature(raw_body=body, headers={"X-Sandbox-Signature": stale_sig})

    with pytest.raises(WebhookPayloadError):
        provider.parse_webhook_event(raw_body=b"{not-json")


@pytest.mark.asyncio
async def test_payment_intent_rejects_paid_order_and_handles_timeout() -> None:
    """Intent creation blocks already-paid orders and maps provider timeouts to 503."""
    user_id = uuid.uuid4()
    order_id = uuid.uuid4()
    session = AsyncMock()
    provider = MagicMock()
    provider.provider_name = "sandbox"

    service = PaymentService(session=session, provider=provider)
    service._payments.get_by_idempotency_key = AsyncMock(return_value=None)  # type: ignore[method-assign]
    service._payments.has_successful_payment_for_order = AsyncMock(return_value=False)  # type: ignore[method-assign]

    paid_order = Order(
        id=order_id,
        order_number="ORD-1",
        user_id=user_id,
        status=OrderStatus.PENDING,
        payment_status=OrderPaymentStatus.PAID,
        currency="USD",
        total_amount=Decimal("50.00"),
    )
    service._orders.get_by_id_for_user = AsyncMock(return_value=paid_order)  # type: ignore[method-assign]

    req = PaymentIntentCreateRequest(order_id=order_id, idempotency_key="pay-idem-0001")
    with pytest.raises(ConflictError, match="already been paid"):
        await service.create_payment_intent(user_id=user_id, payload=req)

    unpaid_order = Order(
        id=order_id,
        order_number="ORD-2",
        user_id=user_id,
        status=OrderStatus.PENDING,
        payment_status=OrderPaymentStatus.PENDING,
        currency="USD",
        total_amount=Decimal("50.00"),
    )
    service._orders.get_by_id_for_user = AsyncMock(return_value=unpaid_order)  # type: ignore[method-assign]
    provider.create_payment_intent = AsyncMock(side_effect=ProviderTimeoutError("timeout"))

    with pytest.raises(ServiceUnavailableError):
        await service.create_payment_intent(user_id=user_id, payload=req)


@pytest.mark.asyncio
async def test_capture_retrieves_provider_state_on_timeout_and_blocks_duplicate() -> None:
    """Uncertain capture timeout verifies via retrieve_payment; duplicate capture raises 409."""
    user_id = uuid.uuid4()
    order_id = uuid.uuid4()
    payment_id = uuid.uuid4()
    now = datetime.now(UTC)

    auth_payment = Payment(
        id=payment_id,
        order_id=order_id,
        user_id=user_id,
        provider="sandbox",
        provider_payment_id="sbx_pay_123",
        provider_order_id="sbx_ord_123",
        idempotency_key="pay-cap-1234",
        request_fingerprint="fp",
        amount=Decimal("75.00"),
        refunded_amount=Decimal("0.00"),
        currency="USD",
        status=PaymentStatus.AUTHORIZED,
        payment_method_type="card",
        created_at=now,
        updated_at=now,
        transactions=[],
    )

    session = AsyncMock()
    provider = MagicMock()
    provider.provider_name = "sandbox"
    provider.capture_payment = AsyncMock(side_effect=ProviderTimeoutError("timed out"))
    provider.retrieve_payment = AsyncMock(
        return_value=ProviderPaymentResult(
            provider="sandbox",
            provider_payment_id="sbx_pay_123",
            provider_order_id="sbx_ord_123",
            provider_transaction_id="sbx_tx_cap_1",
            status=PaymentStatus.CAPTURED,
            amount=Decimal("75.00"),
            currency="USD",
            response_reference="sandbox:retrieve:sbx_pay_123",
        )
    )

    service = PaymentService(session=session, provider=provider)
    service._payments.get_by_id_for_user = AsyncMock(return_value=auth_payment)  # type: ignore[method-assign]
    service._payments.add_transaction = AsyncMock(return_value=MagicMock(spec=PaymentTransaction))  # type: ignore[method-assign]
    service._payments.save = AsyncMock(return_value=auth_payment)  # type: ignore[method-assign]
    service._payments.get_by_id = AsyncMock(return_value=auth_payment)  # type: ignore[method-assign]
    service._orders.get_by_id = AsyncMock(return_value=None)  # type: ignore[method-assign]

    res = await service.capture_payment(payment_id=payment_id, user_id=user_id)
    assert res.status == PaymentStatus.CAPTURED
    provider.retrieve_payment.assert_awaited_once()

    with pytest.raises(ConflictError, match="already been captured"):
        await service.capture_payment(payment_id=payment_id, user_id=user_id)
