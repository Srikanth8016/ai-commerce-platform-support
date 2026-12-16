"""Unit tests for Cart pricing, guest token security, service rules, and Celery task."""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core.exceptions import BadRequestError, ConflictError
from app.infrastructure.celery_app import celery_app
from app.modules.cart.models import CartStatus
from app.modules.cart.pricing import (
    calculate_cart_subtotal,
    calculate_line_subtotal,
    resolve_current_unit_price,
    validate_currency_consistency,
)
from app.modules.cart.schemas import CartItemAddRequest
from app.modules.cart.security import (
    generate_guest_token,
    hash_guest_token,
    verify_guest_token_hash,
)
from app.modules.cart.service import CartService
from app.modules.products.models import ProductStatus
from app.modules.wishlist.schemas import WishlistItemAddRequest
from app.modules.wishlist.service import WishlistService
from app.workers.cart_tasks import expire_stale_carts


def test_guest_token_hashing_and_verification() -> None:
    """Verify secure random guest tokens are hashed and compared safely."""
    raw_1 = generate_guest_token()
    raw_2 = generate_guest_token()
    assert raw_1 != raw_2

    stored_hash = hash_guest_token(raw_1)
    assert stored_hash != raw_1
    assert len(stored_hash) == 64
    assert verify_guest_token_hash(raw_1, stored_hash) is True
    assert verify_guest_token_hash(raw_2, stored_hash) is False


def test_decimal_pricing_and_currency_consistency() -> None:
    """Verify variant override, sale price, base price, and Decimal subtotals."""
    prod = SimpleNamespace(
        base_price=Decimal("100.00"),
        sale_price=Decimal("79.99"),
        currency="USD",
    )
    var_no_override = SimpleNamespace(price_override=None)
    var_override = SimpleNamespace(price_override=Decimal("89.50"))

    assert resolve_current_unit_price(prod, None) == (Decimal("79.99"), "USD")  # type: ignore[arg-type]
    assert resolve_current_unit_price(prod, var_no_override) == (  # type: ignore[arg-type]
        Decimal("79.99"),
        "USD",
    )
    assert resolve_current_unit_price(prod, var_override) == (  # type: ignore[arg-type]
        Decimal("89.50"),
        "USD",
    )

    l1 = calculate_line_subtotal(Decimal("19.99"), 3)
    l2 = calculate_line_subtotal(Decimal("5.50"), 2)
    assert l1 == Decimal("59.97")
    assert l2 == Decimal("11.00")
    assert calculate_cart_subtotal([l1, l2]) == Decimal("70.97")

    with pytest.raises(ConflictError, match="Currency mismatch"):
        validate_currency_consistency(cart_currency="USD", item_currency="EUR")


@pytest.mark.asyncio
async def test_cart_service_rejects_inactive_product_and_insufficient_stock() -> None:
    """Verify inactive product and insufficient stock errors without reserving stock."""
    session = AsyncMock()
    service = CartService(session)

    cart = SimpleNamespace(
        id=uuid.uuid4(),
        status=CartStatus.ACTIVE,
        currency="USD",
        expires_at=datetime.now(UTC) + timedelta(days=7),
        items=[],
    )
    service._repo = MagicMock()
    service._repo.get_active_by_user = AsyncMock(return_value=cart)

    inactive_prod = SimpleNamespace(
        id=uuid.uuid4(),
        status=ProductStatus.DRAFT,
        is_active=True,
    )
    service._repo.get_product_and_variant = AsyncMock(return_value=(inactive_prod, None))

    with pytest.raises(BadRequestError, match="not available"):
        await service.add_item(
            CartItemAddRequest(product_id=inactive_prod.id, quantity=1),
            user_id=uuid.uuid4(),
            guest_token=None,
        )

    active_prod = SimpleNamespace(
        id=uuid.uuid4(),
        status=ProductStatus.ACTIVE,
        is_active=True,
        base_price=Decimal("25.00"),
        sale_price=None,
        currency="USD",
    )
    service._repo.get_product_and_variant = AsyncMock(return_value=(active_prod, None))
    service._repo.get_available_stock = AsyncMock(return_value=2)
    service._repo.get_item_in_cart = AsyncMock(return_value=None)

    with pytest.raises(ConflictError, match="Insufficient stock"):
        await service.add_item(
            CartItemAddRequest(product_id=active_prod.id, quantity=5),
            user_id=uuid.uuid4(),
            guest_token=None,
        )


@pytest.mark.asyncio
async def test_cart_expiration_and_wishlist_duplicate_prevention() -> None:
    """Verify stale cart expiration and wishlist duplicate rejection."""
    session = AsyncMock()
    cart_service = CartService(session)
    stale = SimpleNamespace(id=uuid.uuid4(), status=CartStatus.ACTIVE)
    cart_service._repo = MagicMock()
    cart_service._repo.fetch_expired_active_carts_for_update = AsyncMock(
        side_effect=[[stale], []]
    )

    assert await cart_service.expire_stale_carts(batch_size=50) == 1
    assert stale.status == CartStatus.EXPIRED
    assert await cart_service.expire_stale_carts(batch_size=50) == 0

    wl_service = WishlistService(session)
    user_id = uuid.uuid4()
    wl = SimpleNamespace(id=uuid.uuid4(), user_id=user_id, items=[])
    prod_id = uuid.uuid4()

    wl_service._repo = MagicMock()
    wl_service._repo.get_default_for_user = AsyncMock(return_value=wl)
    wl_service._repo.get_product_and_variant = AsyncMock(
        return_value=(SimpleNamespace(id=prod_id), None)
    )
    wl_service._repo.get_item_in_wishlist = AsyncMock(
        return_value=SimpleNamespace(id=uuid.uuid4())
    )

    with pytest.raises(ConflictError, match="already saved"):
        await wl_service.add_item(user_id, WishlistItemAddRequest(product_id=prod_id))


def test_celery_cart_expiration_task_registered() -> None:
    """Verify expire_stale_carts task is registered on celery_app."""
    assert expire_stale_carts.name == "app.workers.cart_tasks.expire_stale_carts"
    assert "app.workers.cart_tasks" in celery_app.conf.include
