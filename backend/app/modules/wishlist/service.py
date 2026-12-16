"""Business logic service for customer wishlists."""

import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.modules.cart.pricing import resolve_current_unit_price
from app.modules.products.models import ProductStatus
from app.modules.wishlist.models import Wishlist
from app.modules.wishlist.repository import WishlistRepository
from app.modules.wishlist.schemas import (
    WishlistContainsResponse,
    WishlistCreateRequest,
    WishlistItemAddRequest,
    WishlistItemResponse,
    WishlistResponse,
)

DEFAULT_WISHLIST_NAME = "Saved Items"


class WishlistService:
    """Orchestrates customer wishlists without reserving inventory."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repo = WishlistRepository(session)

    async def get_default_wishlist(self, user_id: uuid.UUID) -> WishlistResponse:
        """Get or create the customer's default wishlist."""
        wishlist = await self._get_or_create_default(user_id)
        return await self._build_wishlist_response(wishlist)

    async def list_wishlists(self, user_id: uuid.UUID) -> list[WishlistResponse]:
        """Return all wishlists owned by the customer (creating default if none)."""
        await self._get_or_create_default(user_id)
        lists = await self._repo.list_for_user(user_id)
        return [await self._build_wishlist_response(wl) for wl in lists]

    async def create_named_wishlist(
        self,
        user_id: uuid.UUID,
        payload: WishlistCreateRequest,
    ) -> WishlistResponse:
        """Create a named wishlist for a customer."""
        if await self._repo.get_by_name_for_user(name=payload.name, user_id=user_id) is not None:
            raise ConflictError(f"Wishlist '{payload.name.strip()}' already exists.")

        try:
            wishlist = await self._repo.create_wishlist(
                user_id=user_id,
                name=payload.name,
                is_default=False,
            )
        except IntegrityError as exc:
            raise ConflictError("Wishlist already exists.") from exc

        return await self._build_wishlist_response(wishlist)

    async def add_item(
        self,
        user_id: uuid.UUID,
        payload: WishlistItemAddRequest,
    ) -> WishlistResponse:
        """Save a product/variant to a wishlist (never reserves inventory)."""
        if payload.wishlist_id is not None:
            wishlist = await self._repo.get_by_id_for_user(
                wishlist_id=payload.wishlist_id,
                user_id=user_id,
            )
            if wishlist is None:
                raise NotFoundError("Wishlist not found.")
        else:
            wishlist = await self._get_or_create_default(user_id)

        product, variant = await self._repo.get_product_and_variant(
            product_id=payload.product_id,
            variant_id=payload.variant_id,
        )
        if product is None:
            raise NotFoundError("Product not found.")
        if payload.variant_id is not None and (
            variant is None or variant.product_id != payload.product_id
        ):
            raise BadRequestError("Product variant does not belong to this product.")

        existing = await self._repo.get_item_in_wishlist(
            wishlist_id=wishlist.id,
            product_id=payload.product_id,
            variant_id=payload.variant_id,
        )
        if existing is not None:
            raise ConflictError("Item is already saved in this wishlist.")

        try:
            await self._repo.add_item(
                wishlist_id=wishlist.id,
                product_id=payload.product_id,
                variant_id=payload.variant_id,
            )
        except IntegrityError as exc:
            raise ConflictError("Item is already saved in this wishlist.") from exc

        await self._session.refresh(wishlist)
        return await self._build_wishlist_response(wishlist)

    async def remove_item(self, user_id: uuid.UUID, item_id: uuid.UUID) -> WishlistResponse:
        """Remove an item from a wishlist owned by the customer."""
        item = await self._repo.get_item_by_id_for_user(item_id=item_id, user_id=user_id)
        if item is None:
            raise NotFoundError("Wishlist item not found.")

        wishlist_id = item.wishlist_id
        await self._repo.delete_item(item)

        wishlist = await self._repo.get_by_id_for_user(wishlist_id=wishlist_id, user_id=user_id)
        if wishlist is None:
            raise NotFoundError("Wishlist not found.")
        return await self._build_wishlist_response(wishlist)

    async def clear_default_wishlist(self, user_id: uuid.UUID) -> WishlistResponse:
        """Clear all items from the customer's default wishlist."""
        wishlist = await self._get_or_create_default(user_id)
        await self._repo.clear_wishlist(wishlist.id)
        await self._session.refresh(wishlist)
        return await self._build_wishlist_response(wishlist)

    async def list_default_items(self, user_id: uuid.UUID) -> list[WishlistItemResponse]:
        """List saved items from the customer's default wishlist."""
        resp = await self.get_default_wishlist(user_id)
        return resp.items

    async def contains_product(
        self,
        user_id: uuid.UUID,
        product_id: uuid.UUID,
    ) -> WishlistContainsResponse:
        """Check whether product_id is saved in any of the customer's wishlists."""
        wl_ids = await self._repo.find_wishlists_containing_product(
            user_id=user_id,
            product_id=product_id,
        )
        return WishlistContainsResponse(
            product_id=product_id,
            is_saved=len(wl_ids) > 0,
            wishlist_ids=wl_ids,
        )

    async def _get_or_create_default(self, user_id: uuid.UUID) -> Wishlist:
        wishlist = await self._repo.get_default_for_user(user_id)
        if wishlist is None:
            wishlist = await self._repo.create_wishlist(
                user_id=user_id,
                name=DEFAULT_WISHLIST_NAME,
                is_default=True,
            )
        return wishlist

    async def _build_wishlist_response(self, wishlist: Wishlist) -> WishlistResponse:
        product_ids = [item.product_id for item in wishlist.items]
        stock_map = await self._repo.get_available_stock_map(product_ids)

        item_responses: list[WishlistItemResponse] = []
        for item in wishlist.items:
            product = item.product
            variant = item.variant
            unit_price, currency = resolve_current_unit_price(product, variant)
            available = stock_map.get((item.product_id, item.variant_id), 0)
            is_active = product.status == ProductStatus.ACTIVE and product.is_active

            item_responses.append(
                WishlistItemResponse(
                    id=item.id,
                    wishlist_id=item.wishlist_id,
                    product_id=item.product_id,
                    variant_id=item.variant_id,
                    product_name=product.name,
                    product_slug=product.slug,
                    variant_name=variant.name if variant is not None else None,
                    current_unit_price=unit_price,
                    currency=currency,
                    is_product_active=is_active,
                    available_quantity=available,
                    is_in_stock=available > 0,
                    created_at=item.created_at,
                )
            )

        return WishlistResponse(
            id=wishlist.id,
            name=wishlist.name,
            is_default=wishlist.is_default,
            item_count=len(item_responses),
            items=item_responses,
            created_at=wishlist.created_at,
            updated_at=wishlist.updated_at,
        )
