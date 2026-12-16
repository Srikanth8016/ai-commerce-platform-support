"""Async SQLAlchemy repository for carts, cart items, and stock availability reads."""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.cart.models import Cart, CartItem, CartStatus
from app.modules.inventory.models import Inventory
from app.modules.products.models import Product, ProductVariant


class CartRepository:
    """Database access operations for Cart and CartItem entities."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def _cart_load_options(self) -> tuple[object, ...]:
        return (
            selectinload(Cart.items).selectinload(CartItem.product),
            selectinload(Cart.items).selectinload(CartItem.variant),
        )

    async def get_active_by_user(
        self,
        user_id: uuid.UUID,
        *,
        for_update: bool = False,
    ) -> Cart | None:
        """Fetch active cart for an authenticated user."""
        stmt = (
            select(Cart)
            .where(Cart.user_id == user_id, Cart.status == CartStatus.ACTIVE)
            .options(*self._cart_load_options())  # type: ignore[arg-type]
        )
        if for_update:
            stmt = stmt.with_for_update()
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_by_guest_token_hash(
        self,
        token_hash: str,
        *,
        for_update: bool = False,
    ) -> Cart | None:
        """Fetch a guest cart by SHA-256 token hash."""
        stmt = (
            select(Cart)
            .where(Cart.guest_token_hash == token_hash)
            .options(*self._cart_load_options())  # type: ignore[arg-type]
        )
        if for_update:
            stmt = stmt.with_for_update()
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def create_cart(
        self,
        *,
        user_id: uuid.UUID | None,
        guest_token_hash: str | None,
        currency: str,
        expires_at: datetime,
    ) -> Cart:
        """Persist a new active cart."""
        cart = Cart(
            user_id=user_id,
            guest_token_hash=guest_token_hash,
            status=CartStatus.ACTIVE,
            currency=currency,
            expires_at=expires_at,
        )
        self._session.add(cart)
        await self._session.flush()
        await self._session.refresh(cart)
        return cart

    async def get_item_in_cart(
        self,
        *,
        cart_id: uuid.UUID,
        product_id: uuid.UUID,
        variant_id: uuid.UUID | None,
    ) -> CartItem | None:
        """Find an existing cart item matching product and optional variant."""
        stmt = select(CartItem).where(
            CartItem.cart_id == cart_id,
            CartItem.product_id == product_id,
            CartItem.variant_id.is_(None)
            if variant_id is None
            else CartItem.variant_id == variant_id,
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_item_by_id_for_cart(
        self,
        *,
        item_id: uuid.UUID,
        cart_id: uuid.UUID,
    ) -> CartItem | None:
        """Fetch a cart item scoped strictly to the owning cart."""
        stmt = select(CartItem).where(
            CartItem.id == item_id,
            CartItem.cart_id == cart_id,
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def add_item(
        self,
        *,
        cart_id: uuid.UUID,
        product_id: uuid.UUID,
        variant_id: uuid.UUID | None,
        quantity: int,
        unit_price_snapshot: Decimal,
        currency: str,
    ) -> CartItem:
        """Insert a new item into a cart."""
        item = CartItem(
            cart_id=cart_id,
            product_id=product_id,
            variant_id=variant_id,
            quantity=quantity,
            unit_price_snapshot=unit_price_snapshot,
            currency=currency,
        )
        self._session.add(item)
        await self._session.flush()
        await self._session.refresh(item)
        return item

    async def delete_item(self, item: CartItem) -> None:
        """Delete a single cart item."""
        await self._session.delete(item)
        await self._session.flush()

    async def clear_items(self, cart_id: uuid.UUID) -> None:
        """Remove all items from a cart."""
        await self._session.execute(delete(CartItem).where(CartItem.cart_id == cart_id))
        await self._session.flush()

    async def get_product_and_variant(
        self,
        *,
        product_id: uuid.UUID,
        variant_id: uuid.UUID | None,
    ) -> tuple[Product | None, ProductVariant | None]:
        """Fetch product and optional variant for validation and pricing."""
        product = (
            await self._session.execute(select(Product).where(Product.id == product_id))
        ).scalar_one_or_none()
        variant: ProductVariant | None = None
        if variant_id is not None:
            variant = (
                await self._session.execute(
                    select(ProductVariant).where(ProductVariant.id == variant_id)
                )
            ).scalar_one_or_none()
        return product, variant

    async def get_available_stock(
        self,
        *,
        product_id: uuid.UUID,
        variant_id: uuid.UUID | None,
    ) -> int:
        """Read-only sum of available stock (never reserves inventory)."""
        conditions = [Inventory.product_id == product_id]
        if variant_id is None:
            conditions.append(Inventory.variant_id.is_(None))
        else:
            conditions.append(Inventory.variant_id == variant_id)

        stmt = select(
            func.coalesce(func.sum(Inventory.on_hand_quantity - Inventory.reserved_quantity), 0)
        ).where(*conditions)
        return max(0, int((await self._session.execute(stmt)).scalar_one()))

    async def get_available_stock_map(
        self,
        keys: list[tuple[uuid.UUID, uuid.UUID | None]],
    ) -> dict[tuple[uuid.UUID, uuid.UUID | None], int]:
        """Batch-fetch available stock for cart items to avoid N+1 queries."""
        if not keys:
            return {}
        product_ids = list({pid for pid, _ in keys})
        stmt = (
            select(
                Inventory.product_id,
                Inventory.variant_id,
                func.coalesce(
                    func.sum(Inventory.on_hand_quantity - Inventory.reserved_quantity),
                    0,
                ),
            )
            .where(Inventory.product_id.in_(product_ids))
            .group_by(Inventory.product_id, Inventory.variant_id)
        )
        rows = (await self._session.execute(stmt)).all()
        stock_map: dict[tuple[uuid.UUID, uuid.UUID | None], int] = {}
        for prod_id, var_id, avail in rows:
            stock_map[(prod_id, var_id)] = max(0, int(avail))
        return stock_map

    async def fetch_expired_active_carts_for_update(
        self,
        *,
        now: datetime,
        batch_size: int,
    ) -> list[Cart]:
        """Lock a bounded batch of expired active carts (never touches converted carts)."""
        stmt = (
            select(Cart)
            .where(Cart.status == CartStatus.ACTIVE, Cart.expires_at <= now)
            .order_by(Cart.expires_at.asc())
            .limit(batch_size)
            .with_for_update(skip_locked=True)
        )
        return list((await self._session.execute(stmt)).scalars().all())
