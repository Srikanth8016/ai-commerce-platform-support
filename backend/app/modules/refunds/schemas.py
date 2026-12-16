"""Pydantic v2 schemas for refunds and append-only refund transactions."""

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.refunds.models import RefundStatus, RefundTransactionType


class RefundCreateForReturnRequest(BaseModel):
    """Admin request to issue a backend-calculated refund for an inspected return."""

    idempotency_key: str = Field(min_length=8, max_length=128)
    reason: str | None = Field(default=None, max_length=255)

    @field_validator("idempotency_key")
    @classmethod
    def validate_idempotency_key(cls, value: str) -> str:
        """Trim whitespace and enforce minimum idempotency key length."""
        cleaned = value.strip()
        if len(cleaned) < 8:
            raise ValueError("idempotency_key must be at least 8 non-whitespace characters.")
        return cleaned


class RefundTransactionResponse(BaseModel):
    """Serialized append-only refund financial transaction."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    refund_id: uuid.UUID
    provider_transaction_id: str | None
    transaction_type: RefundTransactionType
    amount: Decimal
    currency: str
    status: str
    provider_reference: str | None
    created_at: datetime


class RefundResponse(BaseModel):
    """Serialized refund record (excludes internal provider secrets)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    refund_number: str
    order_id: uuid.UUID
    payment_id: uuid.UUID
    return_request_id: uuid.UUID | None
    user_id: uuid.UUID
    provider: str
    provider_refund_id: str | None
    amount: Decimal
    currency: str
    status: RefundStatus
    reason: str
    failure_code: str | None
    failure_message: str | None
    requested_at: datetime
    processed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    transactions: list[RefundTransactionResponse]


class RefundListResponse(BaseModel):
    """Paginated list of refunds."""

    items: list[RefundResponse]
    total: int
    limit: int
    offset: int
