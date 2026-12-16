"""Pydantic v2 schemas for shopping cart operations, pricing, and merging."""

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class CartItemAddRequest(BaseModel):
    """Payload for adding a product or variant to the cart."""

    model_config = ConfigDict(extra="forbid")

    product_id: uuid.UUID
    variant_id: uuid.UUID | None = None
    quantity: int = Field(default=1, gt=0, le=1000)


class CartItemUpdateRequest(BaseModel):
    """Payload for updating a cart item's quantity."""

    model_config = ConfigDict(extra="forbid")

    quantity: int = Field(gt=0, le=1000)


class CartMergeRequest(BaseModel):
    """Optional explicit guest token for merging into authenticated customer cart."""

    model_config = ConfigDict(extra="forbid")

    guest_token: str | None = Field(default=None, min_length=16, max_length=256)


class CartItemResponse(BaseModel):
    """Public cart line item with live price and stock revalidation metadata."""

    id: uuid.UUID
    product_id: uuid.UUID
    variant_id: uuid.UUID | None
    product_name: str
    product_slug: str
    variant_name: str | None
    quantity: int
    unit_price_snapshot: Decimal
    current_unit_price: Decimal
    price_changed: bool
    line_subtotal: Decimal
    currency: str
    available_quantity: int
    is_available: bool
    created_at: datetime
    updated_at: datetime


class CartResponse(BaseModel):
    """Public shopping cart representation."""

    id: uuid.UUID
    status: str
    currency: str
    items: list[CartItemResponse]
    item_count: int
    total_quantity: int
    subtotal: Decimal
    has_unavailable_items: bool
    expires_at: datetime
    created_at: datetime
    updated_at: datetime
    issued_guest_token: str | None = Field(
        default=None,
        description="Returned only once when a new guest cart is initially created.",
    )


class CartSummaryResponse(BaseModel):
    """Lightweight cart summary with Decimal subtotal and availability flag."""

    cart_id: uuid.UUID
    status: str
    currency: str
    item_count: int
    total_quantity: int
    subtotal: Decimal
    has_unavailable_items: bool


class MergeSkippedItem(BaseModel):
    """Details about a guest cart item that could not be fully merged."""

    product_id: uuid.UUID
    variant_id: uuid.UUID | None
    requested_quantity: int
    merged_quantity: int
    reason: str


class CartMergeResponse(BaseModel):
    """Result of merging a guest cart into an authenticated customer cart."""

    cart: CartResponse
    merged_item_count: int
    skipped_items: list[MergeSkippedItem]
    already_merged: bool
