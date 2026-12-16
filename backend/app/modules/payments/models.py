"""SQLAlchemy ORM models for payments, payment transactions, and webhook events."""

import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class PaymentStatus(StrEnum):
    """Lifecycle states for a payment attempt."""

    CREATED = "created"
    PENDING = "pending"
    REQUIRES_ACTION = "requires_action"
    AUTHORIZED = "authorized"
    CAPTURED = "captured"
    FAILED = "failed"
    CANCELLED = "cancelled"
    PARTIALLY_REFUNDED = "partially_refunded"
    REFUNDED = "refunded"


class PaymentTransactionType(StrEnum):
    """Immutable audit event types for payment transactions."""

    PAYMENT_INTENT_CREATED = "payment_intent_created"
    AUTHORIZATION = "authorization"
    CAPTURE = "capture"
    CANCELLATION = "cancellation"
    FAILURE = "failure"
    REFUND = "refund"
    REFUND_REVERSAL = "refund_reversal"


class WebhookProcessingStatus(StrEnum):
    """Processing states for inbound provider webhook events."""

    RECEIVED = "received"
    PROCESSING = "processing"
    PROCESSED = "processed"
    FAILED = "failed"
    IGNORED = "ignored"


class Payment(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Payment attempt record linked to an order without storing sensitive card data."""

    __tablename__ = "payments"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "provider",
            "idempotency_key",
            name="uq_payments_user_provider_idempotency",
        ),
        Index(
            "uq_payments_provider_payment_id",
            "provider",
            "provider_payment_id",
            unique=True,
            postgresql_where=text("provider_payment_id IS NOT NULL"),
        ),
        CheckConstraint(
            "amount > 0 AND refunded_amount >= 0 AND refunded_amount <= amount",
            name="amount_valid",
        ),
        CheckConstraint(
            "status IN ('created', 'pending', 'requires_action', 'authorized', "
            "'captured', 'failed', 'cancelled', 'partially_refunded', 'refunded')",
            name="valid_status",
        ),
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
    provider: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    provider_payment_id: Mapped[str | None] = mapped_column(
        String(128),
        index=True,
        nullable=True,
    )
    provider_order_id: Mapped[str | None] = mapped_column(
        String(128),
        index=True,
        nullable=True,
    )
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    request_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    refunded_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("0.00"),
        server_default=text("0.00"),
        nullable=False,
    )
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    status: Mapped[str] = mapped_column(
        String(24),
        default=PaymentStatus.CREATED,
        server_default=text("'created'"),
        index=True,
        nullable=False,
    )
    payment_method_type: Mapped[str] = mapped_column(
        String(64),
        default="card",
        server_default=text("'card'"),
        nullable=False,
    )
    client_token: Mapped[str | None] = mapped_column(String(255), nullable=True)
    failure_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    failure_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    authorized_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    captured_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    failed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    transactions: Mapped[list["PaymentTransaction"]] = relationship(
        back_populates="payment",
        cascade="all, delete-orphan",
        order_by="PaymentTransaction.created_at",
        lazy="selectin",
    )


class PaymentTransaction(Base, UUIDPrimaryKeyMixin):
    """Immutable audit ledger entry for every meaningful payment state change."""

    __tablename__ = "payment_transactions"
    __table_args__ = (
        CheckConstraint("amount >= 0", name="amount_non_negative"),
        CheckConstraint(
            "transaction_type IN ('payment_intent_created', 'authorization', 'capture', "
            "'cancellation', 'failure', 'refund', 'refund_reversal')",
            name="valid_transaction_type",
        ),
    )

    payment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("payments.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    provider_transaction_id: Mapped[str | None] = mapped_column(
        String(128),
        index=True,
        nullable=True,
    )
    transaction_type: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    provider_response_reference: Mapped[str | None] = mapped_column(String(255), nullable=True)
    failure_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        index=True,
        nullable=False,
    )

    payment: Mapped["Payment"] = relationship(back_populates="transactions")


class WebhookEvent(Base, UUIDPrimaryKeyMixin):
    """Deduplicated inbound provider webhook event log."""

    __tablename__ = "webhook_events"
    __table_args__ = (
        UniqueConstraint(
            "provider",
            "provider_event_id",
            name="uq_webhook_events_provider_event_id",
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
        default=WebhookProcessingStatus.RECEIVED,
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
    processed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
