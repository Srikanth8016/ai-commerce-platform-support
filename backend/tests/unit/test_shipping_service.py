"""Unit tests for shipping state machine, sandbox carrier, validation, and service guards."""

import json
import time
import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core.exceptions import BadRequestError, ConflictError, ServiceUnavailableError
from app.modules.orders.models import Order, OrderStatus
from app.modules.orders.models import PaymentStatus as OrderPaymentStatus
from app.modules.shipping.models import Shipment, ShipmentStatus
from app.modules.shipping.providers.base import (
    CarrierTimeoutError,
    ShippingWebhookPayloadError,
    ShippingWebhookSignatureError,
)
from app.modules.shipping.providers.sandbox import (
    SandboxShippingProvider,
    sign_shipping_webhook,
)
from app.modules.shipping.schemas import ShipmentCreateRequest, ShipmentItemCreateInput
from app.modules.shipping.service import (
    ShippingService,
    validate_address_snapshot,
    validate_safe_tracking_url,
)
from app.modules.shipping.transitions import validate_shipment_transition


def test_shipment_state_machine_and_delivered_protection() -> None:
    """State machine allows valid edges and blocks invalid or post-delivered transitions."""
    assert validate_shipment_transition(ShipmentStatus.PENDING, ShipmentStatus.PACKED) == (
        ShipmentStatus.PACKED
    )
    assert validate_shipment_transition(ShipmentStatus.PACKED, ShipmentStatus.DISPATCHED) == (
        ShipmentStatus.DISPATCHED
    )
    assert validate_shipment_transition(
        ShipmentStatus.DISPATCHED, ShipmentStatus.IN_TRANSIT
    ) == ShipmentStatus.IN_TRANSIT
    assert validate_shipment_transition(
        ShipmentStatus.IN_TRANSIT, ShipmentStatus.OUT_FOR_DELIVERY
    ) == ShipmentStatus.OUT_FOR_DELIVERY
    assert validate_shipment_transition(
        ShipmentStatus.OUT_FOR_DELIVERY, ShipmentStatus.DELIVERED
    ) == ShipmentStatus.DELIVERED

    with pytest.raises(ConflictError):
        validate_shipment_transition(ShipmentStatus.PENDING, ShipmentStatus.DISPATCHED)
    with pytest.raises(ConflictError):
        validate_shipment_transition(ShipmentStatus.DELIVERED, ShipmentStatus.IN_TRANSIT)
    with pytest.raises(ConflictError):
        validate_shipment_transition(ShipmentStatus.CANCELLED, ShipmentStatus.PACKED)


def test_address_snapshot_and_tracking_url_validation() -> None:
    """Missing address fields and unsafe tracking URL schemes are rejected."""
    with pytest.raises(BadRequestError, match="missing required fields"):
        validate_address_snapshot({"full_name": "A", "line1": "123 St"})

    with pytest.raises(BadRequestError, match="http:// or https://"):
        validate_safe_tracking_url("javascript:alert(1)")

    assert validate_safe_tracking_url("https://sandbox.shipping.local/track/SIM-TRK-1") == (
        "https://sandbox.shipping.local/track/SIM-TRK-1"
    )


@pytest.mark.asyncio
async def test_sandbox_shipping_provider_and_webhook_crypto() -> None:
    """Sandbox carrier generates SIM-TRK numbers and verifies HMAC-SHA256 webhooks."""
    secret = "ship-secret-xyz"
    provider = SandboxShippingProvider(webhook_secret=secret)

    created = await provider.create_shipment(
        shipment_number="SHP-20261216-ABCD",
        shipping_method="express",
        destination_postal_code="94105",
        destination_country="US",
    )
    assert created.tracking_number.startswith("SIM-TRK-")
    assert created.status == ShipmentStatus.DISPATCHED

    body = json.dumps(
        {
            "event_id": "shp_evt_1",
            "event_type": "shipment.delivered",
            "carrier_shipment_id": created.carrier_shipment_id,
            "location": "San Francisco, CA",
        }
    ).encode("utf-8")
    sig = sign_shipping_webhook(body, secret)
    provider.verify_webhook_signature(raw_body=body, headers={"X-Shipping-Signature": sig})
    parsed = provider.parse_webhook_event(raw_body=body)
    assert parsed.target_status == ShipmentStatus.DELIVERED

    with pytest.raises(ShippingWebhookSignatureError):
        provider.verify_webhook_signature(
            raw_body=body,
            headers={"X-Shipping-Signature": "t=1,v1=invalid"},
        )

    stale = sign_shipping_webhook(body, secret, timestamp=int(time.time()) - 1000)
    with pytest.raises(ShippingWebhookSignatureError, match="replay tolerance"):
        provider.verify_webhook_signature(raw_body=body, headers={"X-Shipping-Signature": stale})

    with pytest.raises(ShippingWebhookPayloadError):
        provider.parse_webhook_event(raw_body=b"{bad")


@pytest.mark.asyncio
async def test_shipping_service_guards_and_dispatch_timeout() -> None:
    """Service rejects unpaid/cancelled orders and maps carrier timeout to 503."""
    session = AsyncMock()
    provider = MagicMock()
    provider.carrier_code = "sandbox"
    service = ShippingService(session=session, provider=provider)

    unpaid_order = Order(
        id=uuid.uuid4(),
        order_number="ORD-1",
        user_id=uuid.uuid4(),
        status=OrderStatus.PENDING,
        payment_status=OrderPaymentStatus.PENDING,
        shipping_address_snapshot={},
    )
    service._orders.get_by_id = AsyncMock(return_value=unpaid_order)  # type: ignore[method-assign]

    req = ShipmentCreateRequest(
        order_id=unpaid_order.id,
        items=[ShipmentItemCreateInput(order_item_id=uuid.uuid4(), quantity=1)],
    )
    with pytest.raises(ConflictError, match="authorized or paid"):
        await service.create_shipment(payload=req, actor_id=uuid.uuid4())

    packed_shipment = Shipment(
        id=uuid.uuid4(),
        shipment_number="SHP-1",
        order_id=unpaid_order.id,
        carrier_code="sandbox",
        shipping_method="standard",
        status=ShipmentStatus.PACKED,
        shipping_address_snapshot={
            "full_name": "Asha",
            "line1": "10 Main St",
            "city": "Austin",
            "state": "TX",
            "postal_code": "78701",
            "country": "US",
        },
    )
    service._shipments.get_by_id = AsyncMock(return_value=packed_shipment)  # type: ignore[method-assign]
    provider.create_shipment = AsyncMock(side_effect=CarrierTimeoutError("timeout"))

    with pytest.raises(ServiceUnavailableError):
        await service.dispatch_shipment(shipment_id=packed_shipment.id, actor_id=uuid.uuid4())
