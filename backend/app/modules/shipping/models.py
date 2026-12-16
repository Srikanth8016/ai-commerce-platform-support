"""SQLAlchemy ORM models for carriers, shipments, items, tracking events, and webhooks."""

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class ShipmentStatus(StrEnum):
    """Lifecycle states for a shipment."""

    PENDING = "pending"
    READY_TO_SHIP = "ready_to_ship"
    PACKED = "packed"
    DISPATCHED = "dispatched"
    IN_TRANSIT = "in_transit"
    OUT_FOR_DELIVERY = "out_for_delivery"
    DELIVERED = "delivered"
    DELIVERY_FAILED = "delivery_failed"
    RETURNED_TO_SENDER = "returned_to_sender"
    CANCELLED = "cancelled"


class TrackingEventSource(StrEnum):
    """Origin of a shipment tracking event."""

    CARRIER = "carrier"
    INTERNAL = "internal"


class ShippingWebhookStatus(StrEnum):
    """Processing states for inbound carrier webhook events."""

    RECEIVED = "received"
    PROCESSING = "processing"
    PROCESSED = "processed"
    FAILED = "failed"
    IGNORED = "ignored"


class ShippingCarrier(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Carrier metadata registry (secrets are stored in env/Settings, never in DB)."""

    __tablename__ = "shipping_carriers"

    code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=text("true"),
        nullable=False,
    )
    supported_services: Mapped[list[str]] = mapped_column(
        JSONB,
        default=list,
        server_default=text("'[]'::jsonb"),
        nullable=False,
    )
    config_metadata: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        default=dict,
        server_default=text("'{}'::jsonb"),
        nullable=False,
    )


class Shipment(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Physical shipment fulfilling all or part of an order."""

    __tablename__ = "shipments"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'ready_to_ship', 'packed', 'dispatched', "
            "'in_transit', 'out_for_delivery', 'delivered', 'delivery_failed', "
            "'returned_to_sender', 'cancelled')",
            name="valid_status",
        ),
        Index("ix_shipments_order_status", "order_id", "status"),
    )

    shipment_number: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        index=True,
        nullable=False,
    )
    order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("orders.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    carrier_code: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    carrier_shipment_id: Mapped[str | None] = mapped_column(
        String(128),
        index=True,
        nullable=True,
    )
    tracking_number: Mapped[str | None] = mapped_column(
        String(128),
        index=True,
        nullable=True,
    )
    tracking_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    shipping_method: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32),
        default=ShipmentStatus.PENDING,
        server_default=text("'pending'"),
        index=True,
        nullable=False,
    )
    shipping_address_snapshot: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    shipped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    estimated_delivery_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    items: Mapped[list["ShipmentItem"]] = relationship(
        back_populates="shipment",
        cascade="all, delete-orphan",
        order_by="ShipmentItem.created_at",
        lazy="selectin",
    )
    tracking_events: Mapped[list["ShipmentTrackingEvent"]] = relationship(
        back_populates="shipment",
        cascade="all, delete-orphan",
        order_by="ShipmentTrackingEvent.event_timestamp",
        lazy="selectin",
    )


class ShipmentItem(Base, UUIDPrimaryKeyMixin):
    """Order item quantity allocated to a specific shipment (supports partial fulfillment)."""

    __tablename__ = "shipment_items"
    __table_args__ = (
        UniqueConstraint(
            "shipment_id",
            "order_item_id",
            name="uq_shipment_items_shipment_order_item",
        ),
        CheckConstraint("quantity > 0", name="quantity_positive"),
    )

    shipment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("shipments.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    order_item_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("order_items.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    shipment: Mapped["Shipment"] = relationship(back_populates="items")


class ShipmentTrackingEvent(Base, UUIDPrimaryKeyMixin):
    """Immutable tracking timeline event for a shipment."""

    __tablename__ = "shipment_tracking_events"
    __table_args__ = (
        CheckConstraint(
            "source IN ('carrier', 'internal')",
            name="valid_source",
        ),
        Index(
            "uq_shipment_tracking_events_provider_event",
            "shipment_id",
            "provider_event_id",
            unique=True,
            postgresql_where=text("provider_event_id IS NOT NULL"),
        ),
    )

    shipment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("shipments.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    event_code: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    description: Mapped[str] = mapped_column(String(500), nullable=False)
    location: Mapped[str | None] = mapped_column(String(200), nullable=True)
    event_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        index=True,
        nullable=False,
    )
    source: Mapped[str] = mapped_column(
        String(24),
        default=TrackingEventSource.INTERNAL,
        server_default=text("'internal'"),
        nullable=False,
    )
    provider_event_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    shipment: Mapped["Shipment"] = relationship(back_populates="tracking_events")


class ShippingWebhookEvent(Base, UUIDPrimaryKeyMixin):
    """Deduplicated inbound carrier webhook log."""

    __tablename__ = "shipping_webhook_events"
    __table_args__ = (
        UniqueConstraint(
            "provider",
            "provider_event_id",
            name="uq_shipping_webhook_events_provider_event_id",
        ),
        CheckConstraint(
            "processing_status IN ('received', 'processing', 'processed', 'failed', 'ignored')",
            name="valid_processing_status",
        ),
    )

    provider: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    provider_event_id: Mapped[str] = mapped_column(String(128), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    sanitized_summary: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        default=dict,
        server_default=text("'{}'::jsonb"),
        nullable=False,
    )
    processing_status: Mapped[str] = mapped_column(
        String(24),
        default=ShippingWebhookStatus.RECEIVED,
        server_default=text("'received'"),
        index=True,
        nullable=False,
    )
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        index=True,
        nullable=False,
    )
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
