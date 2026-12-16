"""Deterministic local sandbox payment provider adapter (no live gateway calls)."""

import hashlib
import hmac
import json
import time
import uuid
from collections.abc import Mapping
from decimal import Decimal, InvalidOperation
from typing import Any

from app.modules.payments.models import PaymentStatus
from app.modules.payments.providers.base import (
    ProviderPaymentResult,
    ProviderRefundResult,
    ProviderRejectedError,
    ProviderWebhookEvent,
    WebhookPayloadError,
    WebhookSignatureError,
)

DEFAULT_SANDBOX_WEBHOOK_TOLERANCE_SECONDS = 300

_EVENT_TYPE_TO_STATUS: dict[str, PaymentStatus] = {
    "payment.pending": PaymentStatus.PENDING,
    "payment.requires_action": PaymentStatus.REQUIRES_ACTION,
    "payment.authorized": PaymentStatus.AUTHORIZED,
    "payment.captured": PaymentStatus.CAPTURED,
    "payment.failed": PaymentStatus.FAILED,
    "payment.cancelled": PaymentStatus.CANCELLED,
    "payment.partially_refunded": PaymentStatus.PARTIALLY_REFUNDED,
    "payment.refunded": PaymentStatus.REFUNDED,
}

_REFUND_EVENT_TO_STATUS: dict[str, tuple[str, PaymentStatus]] = {
    "refund.processing": ("processing", PaymentStatus.CAPTURED),
    "refund.succeeded": ("succeeded", PaymentStatus.REFUNDED),
    "refund.failed": ("failed", PaymentStatus.CAPTURED),
    "refund.cancelled": ("cancelled", PaymentStatus.CAPTURED),
}


def sign_sandbox_webhook(
    raw_body: bytes,
    secret: str,
    *,
    timestamp: int | None = None,
) -> str:
    """Build an HMAC-SHA256 X-Sandbox-Signature header value ('t=<ts>,v1=<hex>')."""
    ts = int(time.time()) if timestamp is None else timestamp
    signed_payload = f"{ts}.".encode() + raw_body
    digest = hmac.new(
        secret.encode("utf-8"),
        signed_payload,
        hashlib.sha256,
    ).hexdigest()
    return f"t={ts},v1={digest}"


class SandboxPaymentProvider:
    """Deterministic local sandbox adapter implementing PaymentProvider."""

    provider_name = "sandbox"

    def __init__(
        self,
        *,
        webhook_secret: str,
        timeout_seconds: float = 15.0,
        tolerance_seconds: int = DEFAULT_SANDBOX_WEBHOOK_TOLERANCE_SECONDS,
    ) -> None:
        self._webhook_secret = webhook_secret
        self._timeout_seconds = timeout_seconds
        self._tolerance_seconds = tolerance_seconds
        self._records: dict[str, ProviderPaymentResult] = {}
        self._refunds: dict[str, ProviderRefundResult] = {}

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
        """Create a deterministic sandbox payment intent."""
        del payment_method_type
        digest = hashlib.sha256(
            f"{order_id}:{idempotency_key}".encode()
        ).hexdigest()[:16]
        provider_payment_id = f"sbx_pay_{digest}"
        provider_order_id = f"sbx_ord_{order_number}"
        result = ProviderPaymentResult(
            provider=self.provider_name,
            provider_payment_id=provider_payment_id,
            provider_order_id=provider_order_id,
            provider_transaction_id=f"sbx_tx_init_{digest}",
            status=PaymentStatus.PENDING,
            amount=amount,
            currency=currency,
            client_token=f"sbx_client_{digest}",
            response_reference=f"sandbox:intent:{provider_payment_id}",
        )
        self._records[provider_payment_id] = result
        return result

    async def retrieve_payment(
        self,
        *,
        provider_payment_id: str,
    ) -> ProviderPaymentResult:
        """Retrieve the latest recorded sandbox state for a provider payment ID."""
        existing = self._records.get(provider_payment_id)
        if existing is not None:
            return existing
        return ProviderPaymentResult(
            provider=self.provider_name,
            provider_payment_id=provider_payment_id,
            provider_order_id=None,
            provider_transaction_id=None,
            status=PaymentStatus.PENDING,
            amount=Decimal("0.00"),
            currency="USD",
            response_reference=f"sandbox:retrieve:{provider_payment_id}",
        )

    async def authorize_payment(
        self,
        *,
        provider_payment_id: str,
        amount: Decimal,
        currency: str,
    ) -> ProviderPaymentResult:
        """Authorize a sandbox payment intent."""
        existing = self._records.get(provider_payment_id)
        order_id = existing.provider_order_id if existing is not None else None
        result = ProviderPaymentResult(
            provider=self.provider_name,
            provider_payment_id=provider_payment_id,
            provider_order_id=order_id,
            provider_transaction_id=f"sbx_tx_auth_{uuid.uuid4().hex[:12]}",
            status=PaymentStatus.AUTHORIZED,
            amount=amount,
            currency=currency,
            client_token=existing.client_token if existing is not None else None,
            response_reference=f"sandbox:auth:{provider_payment_id}",
        )
        self._records[provider_payment_id] = result
        return result

    async def capture_payment(
        self,
        *,
        provider_payment_id: str,
        amount: Decimal,
        currency: str,
    ) -> ProviderPaymentResult:
        """Capture an authorized sandbox payment."""
        existing = self._records.get(provider_payment_id)
        if existing is not None and existing.status == PaymentStatus.FAILED:
            raise ProviderRejectedError(
                "Sandbox payment is in failed state and cannot be captured.",
                failure_code="sandbox_capture_rejected",
                response_reference=f"sandbox:capture_rejected:{provider_payment_id}",
            )
        order_id = existing.provider_order_id if existing is not None else None
        result = ProviderPaymentResult(
            provider=self.provider_name,
            provider_payment_id=provider_payment_id,
            provider_order_id=order_id,
            provider_transaction_id=f"sbx_tx_cap_{uuid.uuid4().hex[:12]}",
            status=PaymentStatus.CAPTURED,
            amount=amount,
            currency=currency,
            client_token=existing.client_token if existing is not None else None,
            response_reference=f"sandbox:capture:{provider_payment_id}",
        )
        self._records[provider_payment_id] = result
        return result

    async def cancel_authorization(
        self,
        *,
        provider_payment_id: str,
    ) -> ProviderPaymentResult:
        """Cancel a pending or authorized sandbox payment."""
        existing = self._records.get(provider_payment_id)
        result = ProviderPaymentResult(
            provider=self.provider_name,
            provider_payment_id=provider_payment_id,
            provider_order_id=existing.provider_order_id if existing is not None else None,
            provider_transaction_id=f"sbx_tx_can_{uuid.uuid4().hex[:12]}",
            status=PaymentStatus.CANCELLED,
            amount=existing.amount if existing is not None else Decimal("0.00"),
            currency=existing.currency if existing is not None else "USD",
            response_reference=f"sandbox:cancel:{provider_payment_id}",
        )
        self._records[provider_payment_id] = result
        return result

    async def create_refund(
        self,
        *,
        provider_payment_id: str,
        amount: Decimal,
        currency: str,
        idempotency_key: str,
        reason: str,
    ) -> ProviderRefundResult:
        """Create a deterministic sandbox refund (no live gateway call)."""
        del reason
        digest = hashlib.sha256(
            f"{provider_payment_id}:{idempotency_key}".encode()
        ).hexdigest()[:16]
        provider_refund_id = f"sbx_ref_{digest}"
        existing = self._refunds.get(provider_refund_id)
        if existing is not None:
            return existing
        result = ProviderRefundResult(
            provider=self.provider_name,
            provider_refund_id=provider_refund_id,
            provider_payment_id=provider_payment_id,
            provider_transaction_id=f"sbx_tx_ref_{digest}",
            status="succeeded",
            amount=amount,
            currency=currency,
            response_reference=f"sandbox:refund:{provider_refund_id}",
        )
        self._refunds[provider_refund_id] = result
        return result

    async def retrieve_refund(
        self,
        *,
        provider_refund_id: str,
    ) -> ProviderRefundResult:
        """Retrieve a recorded sandbox refund."""
        existing = self._refunds.get(provider_refund_id)
        if existing is not None:
            return existing
        return ProviderRefundResult(
            provider=self.provider_name,
            provider_refund_id=provider_refund_id,
            provider_payment_id="unknown",
            provider_transaction_id=None,
            status="pending",
            amount=Decimal("0.00"),
            currency="USD",
            response_reference=f"sandbox:retrieve_refund:{provider_refund_id}",
        )

    def verify_webhook_signature(
        self,
        *,
        raw_body: bytes,
        headers: Mapping[str, str],
    ) -> None:
        """Verify X-Sandbox-Signature ('t=<unix_ts>,v1=<hmac_sha256>') and timestamp."""
        if not self._webhook_secret:
            raise WebhookSignatureError("Webhook secret is not configured.")

        lower_headers = {k.lower(): v for k, v in headers.items()}
        sig_header = lower_headers.get("x-sandbox-signature")
        if not sig_header:
            raise WebhookSignatureError("Missing X-Sandbox-Signature header.")

        parts: dict[str, str] = {}
        for segment in sig_header.split(","):
            if "=" not in segment:
                continue
            key, val = segment.split("=", 1)
            parts[key.strip()] = val.strip()

        ts_raw = parts.get("t")
        v1_sig = parts.get("v1")
        if not ts_raw or not v1_sig:
            raise WebhookSignatureError("Malformed X-Sandbox-Signature header.")

        try:
            ts = int(ts_raw)
        except ValueError as exc:
            raise WebhookSignatureError("Invalid webhook timestamp.") from exc

        now_ts = int(time.time())
        if abs(now_ts - ts) > self._tolerance_seconds:
            raise WebhookSignatureError("Webhook timestamp is outside replay tolerance.")

        signed_payload = f"{ts}.".encode() + raw_body
        expected = hmac.new(
            self._webhook_secret.encode("utf-8"),
            signed_payload,
            hashlib.sha256,
        ).hexdigest()

        if not hmac.compare_digest(expected, v1_sig):
            raise WebhookSignatureError("Invalid webhook signature.")

    def parse_webhook_event(
        self,
        *,
        raw_body: bytes,
    ) -> ProviderWebhookEvent:
        """Parse and validate a verified sandbox webhook JSON payload."""
        try:
            payload: Any = json.loads(raw_body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise WebhookPayloadError("Webhook body is not valid UTF-8 JSON.") from exc

        if not isinstance(payload, dict):
            raise WebhookPayloadError("Webhook payload must be a JSON object.")

        event_id = payload.get("event_id")
        event_type = payload.get("event_type")
        provider_payment_id = payload.get("provider_payment_id")

        if (
            not isinstance(event_id, str)
            or not event_id.strip()
            or not isinstance(event_type, str)
            or not event_type.strip()
            or not isinstance(provider_payment_id, str)
            or not provider_payment_id.strip()
        ):
            raise WebhookPayloadError(
                "Webhook payload must include event_id, event_type, and provider_payment_id."
            )

        refund_mapping = _REFUND_EVENT_TO_STATUS.get(event_type.strip())
        if refund_mapping is not None:
            refund_status: str | None = refund_mapping[0]
            target_status = refund_mapping[1]
        else:
            refund_status = None
            target_status_opt = _EVENT_TYPE_TO_STATUS.get(event_type.strip())
            if target_status_opt is None:
                raise WebhookPayloadError(f"Unsupported webhook event_type: '{event_type}'.")
            target_status = target_status_opt

        parsed_amount: Decimal | None = None
        raw_amount = payload.get("amount")
        if raw_amount is not None:
            try:
                parsed_amount = Decimal(str(raw_amount))
            except InvalidOperation as exc:
                raise WebhookPayloadError("Invalid webhook amount.") from exc

        raw_currency = payload.get("currency")
        parsed_currency = str(raw_currency).strip().upper() if raw_currency is not None else None

        provider_tx_id = payload.get("provider_transaction_id")
        provider_refund_id = payload.get("provider_refund_id")
        failure_code = payload.get("failure_code")
        failure_message = payload.get("failure_message")

        sanitized_summary: dict[str, Any] = {
            "event_id": event_id.strip(),
            "event_type": event_type.strip(),
            "provider_payment_id": provider_payment_id.strip(),
            "target_status": target_status.value,
        }
        if provider_refund_id is not None:
            sanitized_summary["provider_refund_id"] = str(provider_refund_id).strip()
        if refund_status is not None:
            sanitized_summary["refund_status"] = refund_status
        if parsed_amount is not None:
            sanitized_summary["amount"] = str(parsed_amount)
        if parsed_currency is not None:
            sanitized_summary["currency"] = parsed_currency

        return ProviderWebhookEvent(
            provider=self.provider_name,
            provider_event_id=event_id.strip(),
            event_type=event_type.strip(),
            provider_payment_id=provider_payment_id.strip(),
            provider_transaction_id=(
                str(provider_tx_id).strip() if provider_tx_id is not None else None
            ),
            target_status=target_status,
            amount=parsed_amount,
            currency=parsed_currency,
            failure_code=str(failure_code).strip() if failure_code is not None else None,
            failure_message=str(failure_message).strip() if failure_message is not None else None,
            provider_refund_id=(
                str(provider_refund_id).strip() if provider_refund_id is not None else None
            ),
            refund_status=refund_status,
            sanitized_summary=sanitized_summary,
        )
