"""SQLAlchemy ORM models for return policies, return requests, items, and status history."""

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


class ReturnStatus(StrEnum):
    """Lifecycle states for a return request."""

    REQUESTED = "requested"
    APPROVED = "approved"
    REJECTED = "rejected"
    IN_TRANSIT = "in_transit"
    RECEIVED = "received"
    INSPECTING = "inspecting"
    APPROVED_FOR_REFUND = "approved_for_refund"
    PARTIALLY_COMPLETED = "partially_completed"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class ReturnReason(StrEnum):
    """Standardized customer return reasons."""

    DEFECTIVE = "defective"
    DAMAGED = "damaged"
    WRONG_ITEM = "wrong_item"
    MISSING_ITEM = "missing_item"
    SIZE_OR_FIT = "size_or_fit"
    NOT_AS_DESCRIBED = "not_as_described"
    CHANGED_MIND = "changed_mind"
    OTHER = "other"


class ReturnItemCondition(StrEnum):
    """Physical condition recorded during return inspection."""

    UNOPENED = "unopened"
    SELLABLE = "sellable"
    OPENED = "opened"
    DAMAGED = "damaged"
    DEFECTIVE = "defective"
    MISSING_PARTS = "missing_parts"
    UNSELLABLE = "unsellable"


class ReturnPolicy(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Configurable database-backed return policy rules."""

    __tablename__ = "return_policies"
    __table_args__ = (
        CheckConstraint("return_window_days > 0", name="return_window_positive"),
    )

    code: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=text("true"),
        nullable=False,
    )
    return_window_days: Mapped[int] = mapped_column(
        Integer,
        default=30,
        server_default=text("30"),
        nullable=False,
    )
    eligible_order_statuses: Mapped[list[str]] = mapped_column(
        JSONB,
        default=lambda: ["delivered"],
        server_default=text("'[\"delivered\"]'::jsonb"),
        nullable=False,
    )
    non_returnable_category_slugs: Mapped[list[str]] = mapped_column(
        JSONB,
        default=list,
        server_default=text("'[]'::jsonb"),
        nullable=False,
    )
    non_returnable_product_metadata_keys: Mapped[list[str]] = mapped_column(
        JSONB,
        default=lambda: ["non_returnable"],
        server_default=text("'[\"non_returnable\"]'::jsonb"),
        nullable=False,
    )
    allowed_reasons: Mapped[list[str]] = mapped_column(
        JSONB,
        default=lambda: [r.value for r in ReturnReason],
        server_default=text("'[]'::jsonb"),
        nullable=False,
    )
    allow_partial_returns: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=text("true"),
        nullable=False,
    )
    max_return_quantity_per_item: Mapped[int | None] = mapped_column(Integer, nullable=True)
    refund_shipping_on_defective: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=text("true"),
        nullable=False,
    )


class ReturnRequest(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Customer return request linked to a delivered order."""

    __tablename__ = "return_requests"
    __table_args__ = (
        CheckConstraint(
            "status IN ('requested', 'approved', 'rejected', 'in_transit', "
            "'received', 'inspecting', 'approved_for_refund', 'partially_completed', "
            "'completed', 'cancelled')",
            name="valid_status",
        ),
        CheckConstraint(
            "return_reason IN ('defective', 'damaged', 'wrong_item', 'missing_item', "
            "'size_or_fit', 'not_as_described', 'changed_mind', 'other')",
            name="valid_return_reason",
        ),
        Index("ix_return_requests_order_status", "order_id", "status"),
    )

    return_number: Mapped[str] = mapped_column(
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
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(32),
        default=ReturnStatus.REQUESTED,
        server_default=text("'requested'"),
        index=True,
        nullable=False,
    )
    return_reason: Mapped[str] = mapped_column(String(32), nullable=False)
    customer_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    return_carrier_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    return_tracking_number: Mapped[str | None] = mapped_column(
        String(128),
        index=True,
        nullable=True,
    )
    return_shipment_reference: Mapped[str | None] = mapped_column(String(128), nullable=True)
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rejected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    inspected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)

    items: Mapped[list["ReturnItem"]] = relationship(
        back_populates="return_request",
        cascade="all, delete-orphan",
        order_by="ReturnItem.created_at",
        lazy="selectin",
    )
    status_history: Mapped[list["ReturnStatusHistory"]] = relationship(
        back_populates="return_request",
        cascade="all, delete-orphan",
        order_by="ReturnStatusHistory.created_at",
        lazy="selectin",
    )


class ReturnItem(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Per-order-item return quantities, inspection outcomes, and restock tracking."""

    __tablename__ = "return_items"
    __table_args__ = (
        UniqueConstraint(
            "return_request_id",
            "order_item_id",
            name="uq_return_items_request_order_item",
        ),
        CheckConstraint(
            "quantity_requested > 0 AND quantity_approved >= 0 "
            "AND quantity_received >= 0 AND quantity_accepted >= 0 "
            "AND quantity_rejected >= 0 AND quantity_restocked >= 0",
            name="quantities_valid",
        ),
    )

    return_request_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("return_requests.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    order_item_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("order_items.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    quantity_requested: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity_approved: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default=text("0"),
        nullable=False,
    )
    quantity_received: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default=text("0"),
        nullable=False,
    )
    quantity_accepted: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default=text("0"),
        nullable=False,
    )
    quantity_rejected: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default=text("0"),
        nullable=False,
    )
    quantity_restocked: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default=text("0"),
        nullable=False,
    )
    condition: Mapped[str | None] = mapped_column(String(32), nullable=True)
    inspection_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    return_request: Mapped["ReturnRequest"] = relationship(back_populates="items")


class ReturnStatusHistory(Base, UUIDPrimaryKeyMixin):
    """Append-only audit log of return status transitions."""

    __tablename__ = "return_status_history"

    return_request_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("return_requests.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    previous_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    new_status: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    changed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        index=True,
        nullable=False,
    )

    return_request: Mapped["ReturnRequest"] = relationship(back_populates="status_history")


def default_policy_snapshot(policy: ReturnPolicy) -> dict[str, Any]:
    """Return non-sensitive policy summary for explainability."""
    return {
        "code": policy.code,
        "return_window_days": policy.return_window_days,
        "allow_partial_returns": policy.allow_partial_returns,
    }
