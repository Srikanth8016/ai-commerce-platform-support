"""Deterministic local sandbox shipping carrier adapter (no live carrier API calls)."""

import hashlib
import hmac
import json
import time
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from typing import Any

from app.modules.shipping.models import ShipmentStatus
from app.modules.shipping.providers.base import (
    CarrierRejectedError,
    CarrierShipmentResult,
    CarrierWebhookEvent,
    ShippingWebhookPayloadError,
    ShippingWebhookSignatureError,
)

DEFAULT_SHIPPING_WEBHOOK_TOLERANCE_SECONDS = 300

_EVENT_TO_STATUS: dict[str, ShipmentStatus] = {
    "shipment.dispatched": ShipmentStatus.DISPATCHED,
    "shipment.in_transit": ShipmentStatus.IN_TRANSIT,
    "shipment.out_for_delivery": ShipmentStatus.OUT_FOR_DELIVERY,
    "shipment.delivered": ShipmentStatus.DELIVERED,
    "shipment.delivery_failed": ShipmentStatus.DELIVERY_FAILED,
    "shipment.returned_to_sender": ShipmentStatus.RETURNED_TO_SENDER,
    "shipment.cancelled": ShipmentStatus.CANCELLED,
}


def sign_shipping_webhook(
    raw_body: bytes,
    secret: str,
    *,
    timestamp: int | None = None,
) -> str:
    """Build an HMAC-SHA256 X-Shipping-Signature header value ('t=<ts>,v1=<hex>')."""
    ts = int(time.time()) if timestamp is None else timestamp
    signed_payload = f"{ts}.".encode() + raw_body
    digest = hmac.new(
        secret.encode("utf-8"),
        signed_payload,
        hashlib.sha256,
    ).hexdigest()
    return f"t={ts},v1={digest}"


class SandboxShippingProvider:
    """Deterministic local sandbox carrier adapter implementing ShippingProvider."""

    carrier_code = "sandbox"

    def __init__(
        self,
        *,
        webhook_secret: str,
        base_url: str = "https://sandbox.shipping.local",
        timeout_seconds: float = 15.0,
        tolerance_seconds: int = DEFAULT_SHIPPING_WEBHOOK_TOLERANCE_SECONDS,
    ) -> None:
        self._webhook_secret = webhook_secret
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds
        self._tolerance_seconds = tolerance_seconds
        self._records: dict[str, CarrierShipmentResult] = {}

    async def create_shipment(
        self,
        *,
        shipment_number: str,
        shipping_method: str,
        destination_postal_code: str,
        destination_country: str,
    ) -> CarrierShipmentResult:
        """Create a simulated sandbox shipment with clearly marked SIM-TRK tracking."""
        del destination_postal_code, destination_country
        digest = hashlib.sha256(shipment_number.encode()).hexdigest()[:12].upper()
        carrier_shipment_id = f"sim_shp_{digest.lower()}"
        tracking_number = f"SIM-TRK-{digest}"
        tracking_url = f"{self._base_url}/track/{tracking_number}"
        eta_days = 2 if shipping_method.strip().lower() == "express" else 5
        result = CarrierShipmentResult(
            carrier_code=self.carrier_code,
            carrier_shipment_id=carrier_shipment_id,
            tracking_number=tracking_number,
            tracking_url=tracking_url,
            status=ShipmentStatus.DISPATCHED,
            estimated_delivery_at=datetime.now(UTC) + timedelta(days=eta_days),
        )
        self._records[carrier_shipment_id] = result
        return result

    async def retrieve_shipment(
        self,
        *,
        carrier_shipment_id: str,
    ) -> CarrierShipmentResult:
        """Retrieve simulated shipment state."""
        existing = self._records.get(carrier_shipment_id)
        if existing is not None:
            return existing
        return CarrierShipmentResult(
            carrier_code=self.carrier_code,
            carrier_shipment_id=carrier_shipment_id,
            tracking_number=f"SIM-TRK-{carrier_shipment_id[-8:].upper()}",
            tracking_url=f"{self._base_url}/track/{carrier_shipment_id}",
            status=ShipmentStatus.IN_TRANSIT,
            estimated_delivery_at=datetime.now(UTC) + timedelta(days=3),
        )

    async def cancel_shipment(
        self,
        *,
        carrier_shipment_id: str,
    ) -> CarrierShipmentResult:
        """Cancel a simulated shipment unless already delivered."""
        existing = self._records.get(carrier_shipment_id)
        if existing is not None and existing.status == ShipmentStatus.DELIVERED:
            raise CarrierRejectedError("Delivered sandbox shipments cannot be cancelled.")
        tracking_number = (
            existing.tracking_number
            if existing is not None
            else f"SIM-TRK-{carrier_shipment_id[-8:].upper()}"
        )
        tracking_url = (
            existing.tracking_url
            if existing is not None
            else f"{self._base_url}/track/{tracking_number}"
        )
        result = CarrierShipmentResult(
            carrier_code=self.carrier_code,
            carrier_shipment_id=carrier_shipment_id,
            tracking_number=tracking_number,
            tracking_url=tracking_url,
            status=ShipmentStatus.CANCELLED,
            estimated_delivery_at=None,
        )
        self._records[carrier_shipment_id] = result
        return result

    def verify_webhook_signature(
        self,
        *,
        raw_body: bytes,
        headers: Mapping[str, str],
    ) -> None:
        """Verify X-Shipping-Signature ('t=<unix_ts>,v1=<hmac_sha256>') and replay window."""
        if not self._webhook_secret:
            raise ShippingWebhookSignatureError("Shipping webhook secret is not configured.")

        lower_headers = {k.lower(): v for k, v in headers.items()}
        sig_header = lower_headers.get("x-shipping-signature")
        if not sig_header:
            raise ShippingWebhookSignatureError("Missing X-Shipping-Signature header.")

        parts: dict[str, str] = {}
        for segment in sig_header.split(","):
            if "=" not in segment:
                continue
            key, val = segment.split("=", 1)
            parts[key.strip()] = val.strip()

        ts_raw = parts.get("t")
        v1_sig = parts.get("v1")
        if not ts_raw or not v1_sig:
            raise ShippingWebhookSignatureError("Malformed X-Shipping-Signature header.")

        try:
            ts = int(ts_raw)
        except ValueError as exc:
            raise ShippingWebhookSignatureError("Invalid webhook timestamp.") from exc

        now_ts = int(time.time())
        if abs(now_ts - ts) > self._tolerance_seconds:
            raise ShippingWebhookSignatureError("Webhook timestamp is outside replay tolerance.")

        signed_payload = f"{ts}.".encode() + raw_body
        expected = hmac.new(
            self._webhook_secret.encode("utf-8"),
            signed_payload,
            hashlib.sha256,
        ).hexdigest()

        if not hmac.compare_digest(expected, v1_sig):
            raise ShippingWebhookSignatureError("Invalid webhook signature.")

    def parse_webhook_event(
        self,
        *,
        raw_body: bytes,
    ) -> CarrierWebhookEvent:
        """Parse and validate a verified sandbox carrier webhook JSON payload."""
        try:
            payload: Any = json.loads(raw_body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ShippingWebhookPayloadError("Webhook body is not valid UTF-8 JSON.") from exc

        if not isinstance(payload, dict):
            raise ShippingWebhookPayloadError("Webhook payload must be a JSON object.")

        event_id = payload.get("event_id")
        event_type = payload.get("event_type")
        carrier_shipment_id = payload.get("carrier_shipment_id")
        tracking_number = payload.get("tracking_number")

        if not isinstance(event_id, str) or not event_id.strip():
            raise ShippingWebhookPayloadError("Webhook payload must include event_id.")
        if not isinstance(event_type, str) or not event_type.strip():
            raise ShippingWebhookPayloadError("Webhook payload must include event_type.")
        if not carrier_shipment_id and not tracking_number:
            raise ShippingWebhookPayloadError(
                "Webhook payload must include carrier_shipment_id or tracking_number."
            )

        target_status = _EVENT_TO_STATUS.get(event_type.strip())
        if target_status is None:
            raise ShippingWebhookPayloadError(f"Unsupported event_type: '{event_type}'.")

        raw_ts = payload.get("event_timestamp")
        if isinstance(raw_ts, str) and raw_ts.strip():
            try:
                parsed_ts = datetime.fromisoformat(raw_ts.replace("Z", "+00:00"))
                if parsed_ts.tzinfo is None:
                    parsed_ts = parsed_ts.replace(tzinfo=UTC)
            except ValueError as exc:
                raise ShippingWebhookPayloadError("Invalid event_timestamp format.") from exc
        else:
            parsed_ts = datetime.now(UTC)

        description = str(
            payload.get("description") or f"Simulated carrier update: {target_status.value}"
        )[:500]
        location = str(payload["location"])[:200] if payload.get("location") else None
        event_code = str(payload.get("event_code") or event_type.strip().upper())[:64]

        sanitized_summary: dict[str, Any] = {
            "event_id": event_id.strip(),
            "event_type": event_type.strip(),
            "target_status": target_status.value,
            "carrier_shipment_id": carrier_shipment_id,
            "tracking_number": tracking_number,
        }

        return CarrierWebhookEvent(
            carrier_code=self.carrier_code,
            provider_event_id=event_id.strip(),
            event_type=event_type.strip(),
            event_code=event_code,
            carrier_shipment_id=(
                str(carrier_shipment_id).strip() if carrier_shipment_id else None
            ),
            tracking_number=str(tracking_number).strip() if tracking_number else None,
            target_status=target_status,
            description=description,
            location=location,
            event_timestamp=parsed_ts,
            sanitized_summary=sanitized_summary,
        )
