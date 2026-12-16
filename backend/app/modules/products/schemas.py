"""Pydantic v2 schemas for products, images, variants, and filtering."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.slugs import slugify
from app.modules.products.models import ProductStatus


class ProductImageCreate(BaseModel):
    """Payload for attaching image metadata to a product."""

    model_config = ConfigDict(extra="forbid")

    image_url: str = Field(min_length=1, max_length=500, examples=["https://cdn.example.com/p1.jpg"])
    alt_text: str | None = Field(default=None, max_length=255)
    display_order: int = Field(default=0, ge=0)
    is_primary: bool = False

    @field_validator("image_url")
    @classmethod
    def _validate_url(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned.startswith(("http://", "https://")):
            raise ValueError("image_url must start with 'http://' or 'https://'.")
        return cleaned


class ProductImageResponse(BaseModel):
    """Public product image metadata representation."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    product_id: uuid.UUID
    image_url: str
    alt_text: str | None
    display_order: int
    is_primary: bool
    created_at: datetime


class ProductVariantCreate(BaseModel):
    """Payload for creating a product variant."""

    model_config = ConfigDict(extra="forbid")

    sku: str = Field(min_length=1, max_length=64, examples=["SKU-TSHIRT-BLK-M"])
    name: str = Field(min_length=1, max_length=150, examples=["Black / Medium"])
    attributes: dict[str, Any] = Field(
        default_factory=dict,
        examples=[{"color": "black", "size": "M"}],
    )
    price_override: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    is_active: bool = True

    @field_validator("sku")
    @classmethod
    def _normalize_sku(cls, value: str) -> str:
        return value.strip().upper()


class ProductVariantResponse(BaseModel):
    """Public product variant representation."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    product_id: uuid.UUID
    sku: str
    name: str
    attributes: dict[str, Any]
    price_override: Decimal | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ProductCreate(BaseModel):
    """Payload for creating a catalog product (protected audit fields forbidden)."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=200, examples=["Wireless Headphones"])
    slug: str | None = Field(
        default=None,
        min_length=1,
        max_length=220,
        examples=["wireless-headphones"],
    )
    description: str | None = Field(default=None, max_length=10000)
    short_description: str | None = Field(default=None, max_length=500)
    sku: str = Field(min_length=1, max_length=64, examples=["WH-1000XM5"])
    brand: str | None = Field(default=None, max_length=120, examples=["AudioTech"])
    base_price: Decimal = Field(ge=0, max_digits=12, decimal_places=2, examples=["299.99"])
    sale_price: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=12,
        decimal_places=2,
        examples=["249.99"],
    )
    currency: str = Field(default="USD", min_length=3, max_length=3, examples=["USD"])
    status: ProductStatus = ProductStatus.DRAFT
    is_featured: bool = False
    is_active: bool = True
    metadata: dict[str, Any] = Field(default_factory=dict)
    category_ids: list[uuid.UUID] = Field(default_factory=list)

    @field_validator("sku")
    @classmethod
    def _normalize_sku(cls, value: str) -> str:
        return value.strip().upper()

    @field_validator("slug")
    @classmethod
    def _normalize_slug(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return slugify(value, max_length=220)

    @field_validator("currency")
    @classmethod
    def _normalize_currency(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if len(cleaned) != 3 or not cleaned.isalpha():
            raise ValueError("currency must be a 3-letter ISO currency code.")
        return cleaned

    @model_validator(mode="after")
    def _validate_prices(self) -> "ProductCreate":
        if self.sale_price is not None and self.sale_price > self.base_price:
            raise ValueError("sale_price cannot exceed base_price.")
        return self


class ProductUpdate(BaseModel):
    """Partial update payload for an existing product."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=200)
    slug: str | None = Field(default=None, min_length=1, max_length=220)
    description: str | None = Field(default=None, max_length=10000)
    short_description: str | None = Field(default=None, max_length=500)
    sku: str | None = Field(default=None, min_length=1, max_length=64)
    brand: str | None = Field(default=None, max_length=120)
    base_price: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    sale_price: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    status: ProductStatus | None = None
    is_featured: bool | None = None
    is_active: bool | None = None
    metadata: dict[str, Any] | None = None
    category_ids: list[uuid.UUID] | None = None

    @field_validator("sku")
    @classmethod
    def _normalize_sku(cls, value: str | None) -> str | None:
        return value.strip().upper() if value is not None else None

    @field_validator("slug")
    @classmethod
    def _normalize_slug(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return slugify(value, max_length=220)

    @field_validator("currency")
    @classmethod
    def _normalize_currency(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().upper()
        if len(cleaned) != 3 or not cleaned.isalpha():
            raise ValueError("currency must be a 3-letter ISO currency code.")
        return cleaned


class ProductFilter(BaseModel):
    """Query parameters for searching, filtering, sorting, and paginating products."""

    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)
    search: str | None = Field(default=None, max_length=200)
    category_id: uuid.UUID | None = None
    brand: str | None = Field(default=None, max_length=120)
    min_price: Decimal | None = Field(default=None, ge=0)
    max_price: Decimal | None = Field(default=None, ge=0)
    status: ProductStatus | None = None
    is_featured: bool | None = None
    sort_by: Literal["created_at", "base_price", "name", "updated_at"] = "created_at"
    sort_order: Literal["asc", "desc"] = "desc"


class ProductResponse(BaseModel):
    """Public product representation with nested images, variants, and category IDs."""

    id: uuid.UUID
    name: str
    slug: str
    description: str | None
    short_description: str | None
    sku: str
    brand: str | None
    base_price: Decimal
    sale_price: Decimal | None
    currency: str
    status: str
    is_featured: bool
    is_active: bool
    metadata: dict[str, Any]
    category_ids: list[uuid.UUID]
    images: list[ProductImageResponse]
    variants: list[ProductVariantResponse]
    average_rating: Decimal = Decimal("0.00")
    review_count: int = 0
    created_at: datetime
    updated_at: datetime
    created_by: uuid.UUID | None
    updated_by: uuid.UUID | None


class ProductListResponse(BaseModel):
    """Paginated list of products."""

    items: list[ProductResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
