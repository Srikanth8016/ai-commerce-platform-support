"""Unit tests for Product and Category schemas, storage abstraction, and services."""

import uuid
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from pydantic import ValidationError

from app.core.exceptions import BadRequestError, ConflictError
from app.core.slugs import slugify
from app.modules.categories.schemas import CategoryCreate, CategoryUpdate
from app.modules.categories.service import CategoryService
from app.modules.products.models import ProductStatus
from app.modules.products.schemas import (
    ProductCreate,
    ProductFilter,
    ProductImageCreate,
    ProductUpdate,
)
from app.modules.products.service import ProductService
from app.modules.products.storage import ExternalURLMediaStorage


def test_slugify_and_schema_pricing_validation() -> None:
    """Verify slug normalization, Decimal pricing, and protected-field rejection."""
    assert slugify("Wireless Pro Headphones 2026!") == "wireless-pro-headphones-2026"

    valid = ProductCreate(
        name="Wireless Pro",
        sku="wh-100",
        base_price=Decimal("199.99"),
        sale_price=Decimal("149.99"),
    )
    assert valid.sku == "WH-100"
    assert valid.base_price == Decimal("199.99")

    with pytest.raises(ValidationError, match="sale_price cannot exceed base_price"):
        ProductCreate(
            name="Invalid Sale",
            sku="BAD-1",
            base_price=Decimal("100.00"),
            sale_price=Decimal("120.00"),
        )

    with pytest.raises(ValidationError):
        ProductCreate(  # type: ignore[call-arg]
            name="Protected",
            sku="PROT-1",
            base_price=Decimal("10.00"),
            created_by=uuid.uuid4(),
        )


def test_media_storage_url_validation() -> None:
    """Verify ExternalURLMediaStorage accepts HTTP/HTTPS URLs and rejects others."""
    storage = ExternalURLMediaStorage()
    assert storage.resolve_public_url("https://cdn.example.com/img.png") == (
        "https://cdn.example.com/img.png"
    )
    with pytest.raises(ValueError, match="http://"):
        storage.resolve_public_url("ftp://cdn.example.com/img.png")


@pytest.mark.asyncio
async def test_category_circular_hierarchy_prevention() -> None:
    """Verify self-parent and multi-hop circular hierarchies are rejected."""
    session = AsyncMock()
    service = CategoryService(session)

    cat_a_id = uuid.uuid4()
    cat_b_id = uuid.uuid4()
    cat_c_id = uuid.uuid4()

    cat_a = SimpleNamespace(id=cat_a_id, slug="cat-a", parent_id=None)
    cat_b = SimpleNamespace(id=cat_b_id, slug="cat-b", parent_id=cat_a_id)
    cat_c = SimpleNamespace(id=cat_c_id, slug="cat-c", parent_id=cat_b_id)

    lookup = {cat_a_id: cat_a, cat_b_id: cat_b, cat_c_id: cat_c}
    service._repo = MagicMock()
    service._repo.get_by_id = AsyncMock(side_effect=lambda cid: lookup.get(cid))

    with pytest.raises(BadRequestError, match="own parent"):
        await service.update_category(cat_a_id, CategoryUpdate(parent_id=cat_a_id))

    with pytest.raises(BadRequestError, match="Circular category hierarchy"):
        await service.update_category(cat_a_id, CategoryUpdate(parent_id=cat_c_id))


@pytest.mark.asyncio
async def test_category_duplicate_slug_rejected() -> None:
    """Verify duplicate category slug raises ConflictError."""
    session = AsyncMock()
    service = CategoryService(session)
    service._repo = MagicMock()
    service._repo.get_by_slug = AsyncMock(return_value=SimpleNamespace(id=uuid.uuid4()))

    with pytest.raises(ConflictError, match="already exists"):
        await service.create_category(CategoryCreate(name="Electronics"))


@pytest.mark.asyncio
async def test_product_service_duplicate_sku_and_price_filter_validation() -> None:
    """Verify duplicate SKU rejection and min_price > max_price rejection."""
    session = AsyncMock()
    service = ProductService(session)
    service._repo = MagicMock()
    service._repo.get_by_sku = AsyncMock(return_value=SimpleNamespace(id=uuid.uuid4()))

    with pytest.raises(ConflictError, match="SKU"):
        await service.create_product(
            ProductCreate(
                name="Headphones",
                sku="WH-100",
                base_price=Decimal("50.00"),
            ),
            actor_id=uuid.uuid4(),
        )

    with pytest.raises(BadRequestError, match="min_price cannot exceed max_price"):
        await service.list_products(
            ProductFilter(min_price=Decimal("100.00"), max_price=Decimal("50.00")),
            active_only=True,
            allow_sku_search=False,
        )


@pytest.mark.asyncio
async def test_product_service_update_validates_merged_sale_price() -> None:
    """Verify partial update rejects sale_price higher than existing base_price."""
    session = AsyncMock()
    service = ProductService(session)
    prod = SimpleNamespace(
        id=uuid.uuid4(),
        sku="SKU-1",
        slug="sku-1",
        base_price=Decimal("100.00"),
        sale_price=None,
        status=ProductStatus.ACTIVE,
    )
    service._repo = MagicMock()
    service._repo.get_by_id = AsyncMock(return_value=prod)

    with pytest.raises(BadRequestError, match="sale_price cannot exceed base_price"):
        await service.update_product(
            prod.id,
            ProductUpdate(sale_price=Decimal("150.00")),
            actor_id=uuid.uuid4(),
        )


@pytest.mark.asyncio
async def test_add_primary_image_clears_previous_primary() -> None:
    """Verify adding a primary image clears existing primary flag first."""
    session = AsyncMock()
    service = ProductService(session)
    prod_id = uuid.uuid4()
    img_id = uuid.uuid4()

    service._repo = MagicMock()
    service._repo.get_by_id = AsyncMock(return_value=SimpleNamespace(id=prod_id))
    service._repo.clear_primary_image = AsyncMock()
    service._repo.add_image = AsyncMock(
        return_value=SimpleNamespace(
            id=img_id,
            product_id=prod_id,
            image_url="https://cdn.example.com/main.jpg",
            alt_text="Main",
            display_order=0,
            is_primary=True,
            created_at="2026-12-16T00:00:00Z",
        )
    )

    result = await service.add_image(
        prod_id,
        ProductImageCreate(
            image_url="https://cdn.example.com/main.jpg",
            alt_text="Main",
            is_primary=True,
        ),
    )
    service._repo.clear_primary_image.assert_awaited_once_with(prod_id)
    assert result.is_primary is True
