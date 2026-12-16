"""Provider-independent shipping carrier protocol, DTOs, and error types."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol

from app.modules.shipping.models import ShipmentStatus


class CarrierError(Exception):
    """Base exception raised by shipping carrier adapters."""


class CarrierTimeoutError(CarrierError):
    """Raised when a carrier API request times out."""


class CarrierUnavailableError(CarrierError):
    """Raised when a carrier API is temporarily unreachable."""


class CarrierRejectedError(CarrierError):
    """Raised when a carrier rejects shipment creation or cancellation."""


class ShippingWebhookSignatureError(CarrierError):
    """Raised when carrier webhook signature or timestamp verification fails."""


class ShippingWebhookPayloadError(CarrierError):
    """Raised when carrier webhook payload is malformed or missing required fields."""


@dataclass(frozen=True, slots=True)
class CarrierShipmentResult:
    """Normalized carrier response for shipment creation, retrieval, and cancellation."""

    carrier_code: str
    carrier_shipment_id: str
    tracking_number: str
    tracking_url: str
    status: ShipmentStatus
    estimated_delivery_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class CarrierWebhookEvent:
    """Normalized inbound carrier tracking webhook event."""

    carrier_code: str
    provider_event_id: str
    event_type: str
    event_code: str
    carrier_shipment_id: str | None
    tracking_number: str | None
    target_status: ShipmentStatus
    description: str
    location: str | None
    event_timestamp: datetime
    sanitized_summary: dict[str, Any] = field(default_factory=dict)


class ShippingProvider(Protocol):
    """Protocol implemented by all shipping carrier adapters."""

    carrier_code: str

    async def create_shipment(
        self,
        *,
        shipment_number: str,
        shipping_method: str,
        destination_postal_code: str,
        destination_country: str,
    ) -> CarrierShipmentResult:
        """Register/dispatch a shipment with the carrier and return tracking details."""

    async def retrieve_shipment(
        self,
        *,
        carrier_shipment_id: str,
    ) -> CarrierShipmentResult:
        """Retrieve current shipment status and tracking details from the carrier."""

    async def cancel_shipment(
        self,
        *,
        carrier_shipment_id: str,
    ) -> CarrierShipmentResult:
        """Cancel an eligible shipment on the carrier."""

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
    ) -> CarrierWebhookEvent:
        """Parse a verified carrier webhook payload into a normalized event."""
