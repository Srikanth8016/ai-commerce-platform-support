"""Provider-independent payment gateway protocol, DTOs, and error types."""

import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Protocol

from app.modules.payments.models import PaymentStatus


class ProviderError(Exception):
    """Base exception raised by payment provider adapters."""


class ProviderTimeoutError(ProviderError):
    """Raised when a payment provider request times out."""


class ProviderUnavailableError(ProviderError):
    """Raised when a payment provider is temporarily unreachable."""


class ProviderRejectedError(ProviderError):
    """Raised when a payment provider declines or rejects an operation."""

    def __init__(
        self,
        message: str,
        *,
        failure_code: str = "provider_rejected",
        response_reference: str | None = None,
    ) -> None:
        super().__init__(message)
        self.failure_code = failure_code
        self.response_reference = response_reference


class WebhookSignatureError(ProviderError):
    """Raised when webhook signature or timestamp verification fails."""


class WebhookPayloadError(ProviderError):
    """Raised when webhook payload is malformed or missing required fields."""


@dataclass(frozen=True, slots=True)
class ProviderPaymentResult:
    """Normalized provider response for intent, retrieve, authorize, capture, and cancel."""

    provider: str
    provider_payment_id: str
    provider_order_id: str | None
    provider_transaction_id: str | None
    status: PaymentStatus
    amount: Decimal
    currency: str
    client_token: str | None = None
    response_reference: str | None = None
    failure_code: str | None = None
    failure_message: str | None = None


@dataclass(frozen=True, slots=True)
class ProviderRefundResult:
    """Normalized provider response for refund creation and retrieval."""

    provider: str
    provider_refund_id: str
    provider_payment_id: str
    provider_transaction_id: str | None
    status: str
    amount: Decimal
    currency: str
    response_reference: str | None = None
    failure_code: str | None = None
    failure_message: str | None = None


@dataclass(frozen=True, slots=True)
class ProviderWebhookEvent:
    """Normalized inbound webhook event parsed after signature verification."""

    provider: str
    provider_event_id: str
    event_type: str
    provider_payment_id: str
    provider_transaction_id: str | None
    target_status: PaymentStatus
    amount: Decimal | None = None
    currency: str | None = None
    failure_code: str | None = None
    failure_message: str | None = None
    provider_refund_id: str | None = None
    refund_status: str | None = None
    sanitized_summary: dict[str, Any] = field(default_factory=dict)


class PaymentProvider(Protocol):
    """Protocol implemented by all payment gateway adapters."""

    provider_name: str

    async def create_payment_intent(
        self,
        *,
        order_id: uuid.UUID,
        order_number: str,
        amount: Decimal,
        currency: str,
        idempotency_key: str,
        payment_method_type: str,
    ) -> ProviderPaymentResult:
        """Create a payment intent on the provider."""

    async def retrieve_payment(
        self,
        *,
        provider_payment_id: str,
    ) -> ProviderPaymentResult:
        """Retrieve authoritative payment state from the provider."""

    async def authorize_payment(
        self,
        *,
        provider_payment_id: str,
        amount: Decimal,
        currency: str,
    ) -> ProviderPaymentResult:
        """Authorize a previously created payment intent."""

    async def capture_payment(
        self,
        *,
        provider_payment_id: str,
        amount: Decimal,
        currency: str,
    ) -> ProviderPaymentResult:
        """Capture an authorized payment."""

    async def cancel_authorization(
        self,
        *,
        provider_payment_id: str,
    ) -> ProviderPaymentResult:
        """Cancel a pending or authorized payment."""

    async def create_refund(
        self,
        *,
        provider_payment_id: str,
        amount: Decimal,
        currency: str,
        idempotency_key: str,
        reason: str,
    ) -> ProviderRefundResult:
        """Create a full or partial refund on the provider."""

    async def retrieve_refund(
        self,
        *,
        provider_refund_id: str,
    ) -> ProviderRefundResult:
        """Retrieve authoritative refund state from the provider."""

    def verify_webhook_signature(
        self,
        *,
        raw_body: bytes,
        headers: Mapping[str, str],
    ) -> None:
        """Verify cryptographic webhook signature and replay window."""

    def parse_webhook_event(
        self,
        *,
        raw_body: bytes,
    ) -> ProviderWebhookEvent:
        """Parse a verified webhook payload into a normalized ProviderWebhookEvent."""
