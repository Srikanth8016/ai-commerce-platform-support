"""Pydantic v2 schemas for customer wishlists and saved items."""

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class WishlistCreateRequest(BaseModel):
    """Payload for creating a named wishlist."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100, examples=["Holiday Gifts"])


class WishlistItemAddRequest(BaseModel):
    """Payload for saving a product or variant to a wishlist."""

    model_config = ConfigDict(extra="forbid")

    product_id: uuid.UUID
    variant_id: uuid.UUID | None = None
    wishlist_id: uuid.UUID | None = None


class WishlistItemResponse(BaseModel):
    """Public representation of a saved wishlist item with product metadata."""

    id: uuid.UUID
    wishlist_id: uuid.UUID
    product_id: uuid.UUID
    variant_id: uuid.UUID | None
    product_name: str
    product_slug: str
    variant_name: str | None
    current_unit_price: Decimal
    currency: str
    is_product_active: bool
    available_quantity: int
    is_in_stock: bool
    created_at: datetime


class WishlistResponse(BaseModel):
    """Public representation of a customer wishlist."""

    id: uuid.UUID
    name: str
    is_default: bool
    item_count: int
    items: list[WishlistItemResponse]
    created_at: datetime
    updated_at: datetime


class WishlistContainsResponse(BaseModel):
    """Indicates whether a product is saved in the customer's wishlists."""

    product_id: uuid.UUID
    is_saved: bool
    wishlist_ids: list[uuid.UUID]
