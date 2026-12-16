"""Pydantic v2 schemas for checkout, orders, status history, and admin views."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.orders.models import FulfillmentStatus, OrderStatus, PaymentStatus


class AddressSnapshot(BaseModel):
    """Validated shipping/billing address stored as an immutable order snapshot."""

    full_name: str = Field(min_length=2, max_length=150)
    phone_number: str = Field(min_length=5, max_length=32)
    line1: str = Field(min_length=2, max_length=255)
    line2: str | None = Field(default=None, max_length=255)
    city: str = Field(min_length=1, max_length=120)
    state: str = Field(min_length=1, max_length=120)
    postal_code: str = Field(min_length=2, max_length=32)
    country: str = Field(min_length=2, max_length=2)

    @field_validator("country")
    @classmethod
    def normalize_country(cls, value: str) -> str:
        """Normalize ISO country code to uppercase."""
        cleaned = value.strip().upper()
        if len(cleaned) != 2 or not cleaned.isalpha():
            raise ValueError("Country must be a 2-letter ISO code.")
        return cleaned


class CheckoutRequest(BaseModel):
    """Customer checkout request payload."""

    shipping_address: AddressSnapshot
    billing_address: AddressSnapshot | None = None
    shipping_method: str = Field(default="standard", min_length=2, max_length=64)
    customer_notes: str | None = Field(default=None, max_length=1000)
    idempotency_key: str = Field(min_length=8, max_length=128)

    @field_validator("idempotency_key")
    @classmethod
    def validate_idempotency_key(cls, value: str) -> str:
        """Strip whitespace and enforce non-empty idempotency key."""
        cleaned = value.strip()
        if len(cleaned) < 8:
            raise ValueError("idempotency_key must be at least 8 non-whitespace characters.")
        return cleaned


class OrderCancelRequest(BaseModel):
    """Request payload for cancelling an order."""

    reason: str | None = Field(default=None, max_length=255)
    notes: str | None = Field(default=None, max_length=1000)


class AdminOrderStatusUpdateRequest(BaseModel):
    """Admin request payload for transitioning an order's lifecycle status."""

    status: OrderStatus
    reason: str | None = Field(default=None, max_length=255)
    notes: str | None = Field(default=None, max_length=1000)
    payment_status: PaymentStatus | None = None
    fulfillment_status: FulfillmentStatus | None = None


class OrderItemResponse(BaseModel):
    """Serialized historical order line item."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    product_id: uuid.UUID | None
    variant_id: uuid.UUID | None
    product_name_snapshot: str
    sku_snapshot: str
    variant_name_snapshot: str | None
    unit_price: Decimal
    quantity: int
    line_subtotal: Decimal
    currency: str
    product_metadata_snapshot: dict[str, Any]
    created_at: datetime


class OrderStatusHistoryResponse(BaseModel):
    """Serialized order status audit event."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    order_id: uuid.UUID
    previous_status: str | None
    new_status: str
    reason: str | None
    notes: str | None
    changed_by: uuid.UUID | None
    created_at: datetime


class OrderResponse(BaseModel):
    """Customer-facing order representation."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    order_number: str
    user_id: uuid.UUID
    status: OrderStatus
    payment_status: PaymentStatus
    fulfillment_status: FulfillmentStatus
    currency: str
    subtotal: Decimal
    discount_amount: Decimal
    tax_amount: Decimal
    shipping_amount: Decimal
    total_amount: Decimal
    shipping_address_snapshot: dict[str, Any]
    billing_address_snapshot: dict[str, Any]
    shipping_method: str | None
    customer_notes: str | None
    refund_required: bool
    confirmed_at: datetime | None
    cancelled_at: datetime | None
    created_at: datetime
    updated_at: datetime
    items: list[OrderItemResponse]


class AdminOrderResponse(OrderResponse):
    """Admin-facing order representation including audit history and idempotency key."""

    idempotency_key: str
    status_history: list[OrderStatusHistoryResponse]


class OrderListResponse(BaseModel):
    """Paginated list of customer orders."""

    items: list[OrderResponse]
    total: int
    limit: int
    offset: int


class AdminOrderListResponse(BaseModel):
    """Paginated list of admin orders."""

    items: list[AdminOrderResponse]
    total: int
    limit: int
    offset: int


class OrderStatusCount(BaseModel):
    """Order count and gross total per status."""

    status: str
    count: int
    total_amount: Decimal


class OrderSummaryResponse(BaseModel):
    """Admin operational summary of orders."""

    total_orders: int
    total_revenue: Decimal
    pending_orders: int
    cancelled_orders: int
    refund_required_orders: int
    by_status: list[OrderStatusCount]
