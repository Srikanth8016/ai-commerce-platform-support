"""Async SQLAlchemy repository for customer wishlists and saved items."""

import uuid

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.inventory.models import Inventory
from app.modules.products.models import Product, ProductVariant
from app.modules.wishlist.models import Wishlist, WishlistItem


class WishlistRepository:
    """Database access operations for Wishlist and WishlistItem entities."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def _wishlist_load_options(self) -> tuple[object, ...]:
        return (
            selectinload(Wishlist.items).selectinload(WishlistItem.product),
            selectinload(Wishlist.items).selectinload(WishlistItem.variant),
        )

    async def get_default_for_user(self, user_id: uuid.UUID) -> Wishlist | None:
        """Fetch the default wishlist for a customer."""
        stmt = (
            select(Wishlist)
            .where(Wishlist.user_id == user_id, Wishlist.is_default.is_(True))
            .options(*self._wishlist_load_options())  # type: ignore[arg-type]
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_by_id_for_user(
        self,
        *,
        wishlist_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> Wishlist | None:
        """Fetch a wishlist strictly scoped to its owning customer."""
        stmt = (
            select(Wishlist)
            .where(Wishlist.id == wishlist_id, Wishlist.user_id == user_id)
            .options(*self._wishlist_load_options())  # type: ignore[arg-type]
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_by_name_for_user(
        self,
        *,
        name: str,
        user_id: uuid.UUID,
    ) -> Wishlist | None:
        """Fetch a named wishlist for a customer."""
        stmt = select(Wishlist).where(
            Wishlist.user_id == user_id,
            Wishlist.name == name.strip(),
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def list_for_user(self, user_id: uuid.UUID) -> list[Wishlist]:
        """List all wishlists owned by a customer."""
        stmt = (
            select(Wishlist)
            .where(Wishlist.user_id == user_id)
            .options(*self._wishlist_load_options())  # type: ignore[arg-type]
            .order_by(Wishlist.is_default.desc(), Wishlist.created_at.asc())
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def create_wishlist(
        self,
        *,
        user_id: uuid.UUID,
        name: str,
        is_default: bool,
    ) -> Wishlist:
        """Create a new wishlist for a customer."""
        wishlist = Wishlist(
            user_id=user_id,
            name=name.strip(),
            is_default=is_default,
        )
        self._session.add(wishlist)
        await self._session.flush()
        await self._session.refresh(wishlist)
        return wishlist

    async def get_item_in_wishlist(
        self,
        *,
        wishlist_id: uuid.UUID,
        product_id: uuid.UUID,
        variant_id: uuid.UUID | None,
    ) -> WishlistItem | None:
        """Check if product/variant is already saved in the wishlist."""
        stmt = select(WishlistItem).where(
            WishlistItem.wishlist_id == wishlist_id,
            WishlistItem.product_id == product_id,
            WishlistItem.variant_id.is_(None)
            if variant_id is None
            else WishlistItem.variant_id == variant_id,
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_item_by_id_for_user(
        self,
        *,
        item_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> WishlistItem | None:
        """Fetch a wishlist item only if its parent wishlist belongs to user_id."""
        stmt = (
            select(WishlistItem)
            .join(Wishlist, WishlistItem.wishlist_id == Wishlist.id)
            .where(WishlistItem.id == item_id, Wishlist.user_id == user_id)
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def add_item(
        self,
        *,
        wishlist_id: uuid.UUID,
        product_id: uuid.UUID,
        variant_id: uuid.UUID | None,
    ) -> WishlistItem:
        """Persist a new saved item in a wishlist."""
        item = WishlistItem(
            wishlist_id=wishlist_id,
            product_id=product_id,
            variant_id=variant_id,
        )
        self._session.add(item)
        await self._session.flush()
        await self._session.refresh(item)
        return item

    async def delete_item(self, item: WishlistItem) -> None:
        """Remove a single wishlist item."""
        await self._session.delete(item)
        await self._session.flush()

    async def clear_wishlist(self, wishlist_id: uuid.UUID) -> None:
        """Delete all items inside a wishlist."""
        await self._session.execute(
            delete(WishlistItem).where(WishlistItem.wishlist_id == wishlist_id)
        )
        await self._session.flush()

    async def find_wishlists_containing_product(
        self,
        *,
        user_id: uuid.UUID,
        product_id: uuid.UUID,
    ) -> list[uuid.UUID]:
        """Return wishlist IDs owned by user_id containing product_id."""
        stmt = (
            select(WishlistItem.wishlist_id)
            .join(Wishlist, WishlistItem.wishlist_id == Wishlist.id)
            .where(Wishlist.user_id == user_id, WishlistItem.product_id == product_id)
            .distinct()
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def get_product_and_variant(
        self,
        *,
        product_id: uuid.UUID,
        variant_id: uuid.UUID | None,
    ) -> tuple[Product | None, ProductVariant | None]:
        """Validate product and optional variant references."""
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

    async def get_available_stock_map(
        self,
        product_ids: list[uuid.UUID],
    ) -> dict[tuple[uuid.UUID, uuid.UUID | None], int]:
        """Batch-fetch available stock for wishlist items without reserving stock."""
        if not product_ids:
            return {}
        stmt = (
            select(
                Inventory.product_id,
                Inventory.variant_id,
                func.coalesce(
                    func.sum(Inventory.on_hand_quantity - Inventory.reserved_quantity),
                    0,
                ),
            )
            .where(Inventory.product_id.in_(list(set(product_ids))))
            .group_by(Inventory.product_id, Inventory.variant_id)
        )
        rows = (await self._session.execute(stmt)).all()
        return {(pid, vid): max(0, int(avail)) for pid, vid, avail in rows}
