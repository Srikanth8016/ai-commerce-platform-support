"""Pydantic v2 schemas for payments, transactions, webhooks, and reconciliation."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.payments.models import (
    PaymentStatus,
    PaymentTransactionType,
    WebhookProcessingStatus,
)


class PaymentIntentCreateRequest(BaseModel):
    """Customer request to initiate payment for an existing order.

    Amount and currency are never accepted from the frontend; they are always
    loaded from the persisted order.
    """

    order_id: uuid.UUID
    payment_method_type: str = Field(default="card", min_length=2, max_length=64)
    idempotency_key: str = Field(min_length=8, max_length=128)

    @field_validator("idempotency_key")
    @classmethod
    def validate_idempotency_key(cls, value: str) -> str:
        """Trim whitespace and enforce minimum idempotency key length."""
        cleaned = value.strip()
        if len(cleaned) < 8:
            raise ValueError("idempotency_key must be at least 8 non-whitespace characters.")
        return cleaned


class PaymentTransactionResponse(BaseModel):
    """Safe audit record of a payment transaction event."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    payment_id: uuid.UUID
    provider_transaction_id: str | None
    transaction_type: PaymentTransactionType
    amount: Decimal
    currency: str
    status: str
    provider_response_reference: str | None
    failure_code: str | None
    created_at: datetime


class PaymentResponse(BaseModel):
    """Safe customer/admin payment representation (never exposes credentials or card data)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    order_id: uuid.UUID
    user_id: uuid.UUID
    provider: str
    provider_payment_id: str | None
    provider_order_id: str | None
    amount: Decimal
    refunded_amount: Decimal
    currency: str
    status: PaymentStatus
    payment_method_type: str
    client_token: str | None
    failure_code: str | None
    failure_message: str | None
    authorized_at: datetime | None
    captured_at: datetime | None
    failed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    transactions: list[PaymentTransactionResponse]


class PaymentListResponse(BaseModel):
    """Paginated list of payments."""

    items: list[PaymentResponse]
    total: int
    limit: int
    offset: int


class WebhookAckResponse(BaseModel):
    """Acknowledgement returned to the payment provider after webhook processing."""

    status: str
    provider: str
    provider_event_id: str
    processing_status: WebhookProcessingStatus


class ReconciliationMismatchItem(BaseModel):
    """Single reconciliation discrepancy detected without destructive auto-mutation."""

    category: str
    payment_id: uuid.UUID | None = None
    order_id: uuid.UUID | None = None
    provider: str
    provider_payment_id: str | None = None
    local_status: str | None = None
    provider_status: str | None = None
    detail: str


class ReconciliationReportResponse(BaseModel):
    """Non-destructive admin reconciliation report."""

    generated_at: datetime
    provider_captured_local_pending: list[ReconciliationMismatchItem]
    local_captured_provider_failed: list[ReconciliationMismatchItem]
    duplicate_provider_payment_ids: list[dict[str, Any]]
    unprocessed_webhook_events: int
    stale_pending_payments: int
    total_discrepancies: int
