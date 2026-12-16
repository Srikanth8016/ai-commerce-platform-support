"""SQLAlchemy ORM models for inventory stock, immutable transactions, and reservations."""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class InventoryTransactionType(StrEnum):
    """Supported immutable inventory ledger transaction types."""

    STOCK_RECEIVED = "stock_received"
    STOCK_ADJUSTMENT = "stock_adjustment"
    STOCK_RESERVED = "stock_reserved"
    STOCK_RELEASED = "stock_released"
    STOCK_DEDUCTED = "stock_deducted"
    STOCK_RETURNED = "stock_returned"
    STOCK_DAMAGED = "stock_damaged"


class ReservationStatus(StrEnum):
    """Lifecycle statuses for inventory reservations."""

    ACTIVE = "active"
    CONFIRMED = "confirmed"
    RELEASED = "released"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class Inventory(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Warehouse stock record for a product or specific variant."""

    __tablename__ = "inventory"
    __table_args__ = (
        CheckConstraint("on_hand_quantity >= 0", name="on_hand_non_negative"),
        CheckConstraint("reserved_quantity >= 0", name="reserved_non_negative"),
        CheckConstraint("reorder_level >= 0", name="reorder_level_non_negative"),
        CheckConstraint(
            "reserved_quantity <= on_hand_quantity",
            name="reserved_lte_on_hand",
        ),
        Index(
            "uq_inventory_product_warehouse_no_variant",
            "product_id",
            "warehouse_code",
            unique=True,
            postgresql_where=text("variant_id IS NULL"),
        ),
        Index(
            "uq_inventory_product_variant_warehouse",
            "product_id",
            "variant_id",
            "warehouse_code",
            unique=True,
            postgresql_where=text("variant_id IS NOT NULL"),
        ),
    )

    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("products.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    variant_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("product_variants.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    warehouse_code: Mapped[str] = mapped_column(
        String(64),
        default="DEFAULT",
        server_default=text("'DEFAULT'"),
        index=True,
        nullable=False,
    )
    on_hand_quantity: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default=text("0"),
        nullable=False,
    )
    reserved_quantity: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default=text("0"),
        nullable=False,
    )
    reorder_level: Mapped[int] = mapped_column(
        Integer,
        default=10,
        server_default=text("10"),
        nullable=False,
    )

    transactions: Mapped[list["InventoryTransaction"]] = relationship(
        back_populates="inventory",
        cascade="all, delete-orphan",
    )
    reservations: Mapped[list["InventoryReservation"]] = relationship(
        back_populates="inventory",
        cascade="all, delete-orphan",
    )

    @property
    def available_quantity(self) -> int:
        """Return purchasable stock: on_hand_quantity - reserved_quantity."""
        return self.on_hand_quantity - self.reserved_quantity


class InventoryTransaction(Base, UUIDPrimaryKeyMixin):
    """Immutable inventory ledger entry recording every stock mutation."""

    __tablename__ = "inventory_transactions"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity_positive"),
    )

    inventory_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventory.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    transaction_type: Mapped[str] = mapped_column(
        String(32),
        index=True,
        nullable=False,
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    reference_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reference_id: Mapped[str | None] = mapped_column(
        String(128),
        index=True,
        nullable=True,
    )
    idempotency_key: Mapped[str | None] = mapped_column(
        String(128),
        unique=True,
        index=True,
        nullable=True,
    )
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    performed_by: Mapped[uuid.UUID | None] = mapped_column(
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

    inventory: Mapped["Inventory"] = relationship(back_populates="transactions")


class InventoryReservation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Temporary stock reservation supporting expiration, release, and confirmation."""

    __tablename__ = "inventory_reservations"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint(
            "status IN ('active', 'confirmed', 'released', 'expired', 'cancelled')",
            name="valid_status",
        ),
        Index(
            "uq_inventory_reservations_active_ref",
            "inventory_id",
            "reservation_reference",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
    )

    inventory_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventory.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    order_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        index=True,
        nullable=True,
    )
    reservation_reference: Mapped[str] = mapped_column(
        String(128),
        index=True,
        nullable=False,
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24),
        default=ReservationStatus.ACTIVE,
        server_default=text("'active'"),
        index=True,
        nullable=False,
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        index=True,
        nullable=False,
    )

    inventory: Mapped["Inventory"] = relationship(back_populates="reservations")
