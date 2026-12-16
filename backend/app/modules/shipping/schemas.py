"""Pydantic v2 schemas for shipments, items, tracking events, and webhooks."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.shipping.models import (
    ShipmentStatus,
    ShippingWebhookStatus,
    TrackingEventSource,
)


class ShipmentItemCreateInput(BaseModel):
    """Requested order item quantity to allocate to a shipment."""

    order_item_id: uuid.UUID
    quantity: int = Field(gt=0, le=10000)


class ShipmentCreateRequest(BaseModel):
    """Admin request to create a full or partial shipment for an eligible order."""

    order_id: uuid.UUID
    carrier_code: str = Field(default="sandbox", min_length=2, max_length=32)
    shipping_method: str | None = Field(default=None, min_length=2, max_length=64)
    items: list[ShipmentItemCreateInput] = Field(min_length=1)

    @field_validator("carrier_code")
    @classmethod
    def normalize_carrier_code(cls, value: str) -> str:
        """Normalize carrier code to lowercase."""
        return value.strip().lower()


class ShipmentCancelRequest(BaseModel):
    """Admin request to cancel an eligible shipment."""

    reason: str | None = Field(default=None, max_length=255)


class InternalTrackingEventCreateRequest(BaseModel):
    """Admin request to record an internal tracking event and transition shipment status."""

    status: ShipmentStatus
    event_code: str = Field(min_length=2, max_length=64)
    description: str = Field(min_length=2, max_length=500)
    location: str | None = Field(default=None, max_length=200)
    event_timestamp: datetime | None = None


class ShipmentItemResponse(BaseModel):
    """Serialized shipment line item allocation."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    order_item_id: uuid.UUID
    quantity: int
    created_at: datetime


class CustomerTrackingEventResponse(BaseModel):
    """Customer-safe tracking timeline entry (excludes internal actor/provider IDs)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    event_code: str
    status: ShipmentStatus
    description: str
    location: str | None
    event_timestamp: datetime
    source: TrackingEventSource


class AdminTrackingEventResponse(CustomerTrackingEventResponse):
    """Admin tracking timeline entry including actor and provider event ID."""

    provider_event_id: str | None
    actor_id: uuid.UUID | None
    created_at: datetime


class CustomerShipmentResponse(BaseModel):
    """Customer-safe shipment representation (excludes internal carrier/address PII)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    shipment_number: str
    order_id: uuid.UUID
    carrier_code: str
    tracking_number: str | None
    tracking_url: str | None
    shipping_method: str
    status: ShipmentStatus
    shipped_at: datetime | None
    estimated_delivery_at: datetime | None
    delivered_at: datetime | None
    cancelled_at: datetime | None
    created_at: datetime
    items: list[ShipmentItemResponse]
    tracking_events: list[CustomerTrackingEventResponse]


class AdminShipmentResponse(BaseModel):
    """Full administrative shipment representation."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    shipment_number: str
    order_id: uuid.UUID
    carrier_code: str
    carrier_shipment_id: str | None
    tracking_number: str | None
    tracking_url: str | None
    shipping_method: str
    status: ShipmentStatus
    shipping_address_snapshot: dict[str, Any]
    shipped_at: datetime | None
    estimated_delivery_at: datetime | None
    delivered_at: datetime | None
    cancelled_at: datetime | None
    created_at: datetime
    updated_at: datetime
    items: list[ShipmentItemResponse]
    tracking_events: list[AdminTrackingEventResponse]


class AdminShipmentListResponse(BaseModel):
    """Paginated list of shipments for administrators."""

    items: list[AdminShipmentResponse]
    total: int
    limit: int
    offset: int


class ShipmentStatusCount(BaseModel):
    """Shipment count grouped by status."""

    status: str
    count: int


class ShipmentSummaryResponse(BaseModel):
    """Admin operational summary of shipments."""

    total_shipments: int
    by_status: list[ShipmentStatusCount]


class ShippingWebhookAckResponse(BaseModel):
    """Acknowledgement returned to the carrier after webhook processing."""

    status: str
    provider: str
    provider_event_id: str
    processing_status: ShippingWebhookStatus
