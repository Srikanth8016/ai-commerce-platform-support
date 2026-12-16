"""Business logic service for persistent customer/guest carts and cart merging."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError, UnauthorizedError
from app.modules.cart.models import Cart, CartStatus
from app.modules.cart.pricing import (
    calculate_cart_subtotal,
    calculate_line_subtotal,
    resolve_current_unit_price,
    validate_currency_consistency,
)
from app.modules.cart.repository import CartRepository
from app.modules.cart.schemas import (
    CartItemAddRequest,
    CartItemResponse,
    CartItemUpdateRequest,
    CartMergeResponse,
    CartResponse,
    CartSummaryResponse,
    MergeSkippedItem,
)
from app.modules.cart.security import (
    CUSTOMER_CART_TTL_DAYS,
    GUEST_CART_TTL_DAYS,
    generate_guest_token,
    hash_guest_token,
)
from app.modules.products.models import Product, ProductStatus, ProductVariant


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


class CartService:
    """Orchestrates cart lifecycle, pricing revalidation, stock checks, and merging."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repo = CartRepository(session)

    async def get_cart(
        self,
        *,
        user_id: uuid.UUID | None,
        guest_token: str | None,
    ) -> CartResponse:
        """Retrieve active cart for user or guest (creating one if none exists)."""
        cart, issued_token = await self._resolve_or_create_active_cart(
            user_id=user_id,
            guest_token=guest_token,
        )
        return await self._build_cart_response(cart, issued_guest_token=issued_token)

    async def get_summary(
        self,
        *,
        user_id: uuid.UUID | None,
        guest_token: str | None,
    ) -> CartSummaryResponse:
        """Return lightweight cart summary with live subtotal and availability."""
        cart_resp = await self.get_cart(user_id=user_id, guest_token=guest_token)
        return CartSummaryResponse(
            cart_id=cart_resp.id,
            status=cart_resp.status,
            currency=cart_resp.currency,
            item_count=cart_resp.item_count,
            total_quantity=cart_resp.total_quantity,
            subtotal=cart_resp.subtotal,
            has_unavailable_items=cart_resp.has_unavailable_items,
        )

    async def add_item(
        self,
        payload: CartItemAddRequest,
        *,
        user_id: uuid.UUID | None,
        guest_token: str | None,
    ) -> CartResponse:
        """Add or increment a product/variant in the active cart without reserving stock."""
        cart, issued_token = await self._resolve_or_create_active_cart(
            user_id=user_id,
            guest_token=guest_token,
            for_update=True,
        )

        product, variant = await self._validate_purchasable_item(
            product_id=payload.product_id,
            variant_id=payload.variant_id,
        )
        unit_price, item_currency = resolve_current_unit_price(product, variant)

        if not cart.items:
            cart.currency = item_currency
        else:
            validate_currency_consistency(cart_currency=cart.currency, item_currency=item_currency)

        available = await self._repo.get_available_stock(
            product_id=payload.product_id,
            variant_id=payload.variant_id,
        )

        existing_item = await self._repo.get_item_in_cart(
            cart_id=cart.id,
            product_id=payload.product_id,
            variant_id=payload.variant_id,
        )
        desired_qty = (
            existing_item.quantity + payload.quantity
            if existing_item is not None
            else payload.quantity
        )
        if desired_qty > available:
            raise ConflictError(
                "Insufficient stock for cart item "
                f"(requested={desired_qty}, available={available})."
            )

        if existing_item is not None:
            existing_item.quantity = desired_qty
            existing_item.unit_price_snapshot = unit_price
            existing_item.currency = item_currency
            await self._session.flush()
        else:
            try:
                await self._repo.add_item(
                    cart_id=cart.id,
                    product_id=payload.product_id,
                    variant_id=payload.variant_id,
                    quantity=desired_qty,
                    unit_price_snapshot=unit_price,
                    currency=item_currency,
                )
            except IntegrityError as exc:
                raise ConflictError("Duplicate cart item conflict.") from exc

        await self._session.refresh(cart)
        return await self._build_cart_response(cart, issued_guest_token=issued_token)

    async def update_item(
        self,
        item_id: uuid.UUID,
        payload: CartItemUpdateRequest,
        *,
        user_id: uuid.UUID | None,
        guest_token: str | None,
    ) -> CartResponse:
        """Update an existing cart item's quantity after stock and price validation."""
        cart = await self._require_existing_active_cart(
            user_id=user_id,
            guest_token=guest_token,
            for_update=True,
        )
        item = await self._repo.get_item_by_id_for_cart(item_id=item_id, cart_id=cart.id)
        if item is None:
            raise NotFoundError("Cart item not found.")

        product, variant = await self._validate_purchasable_item(
            product_id=item.product_id,
            variant_id=item.variant_id,
        )
        available = await self._repo.get_available_stock(
            product_id=item.product_id,
            variant_id=item.variant_id,
        )
        if payload.quantity > available:
            raise ConflictError(
                f"Insufficient stock for cart item "
                f"(requested={payload.quantity}, available={available})."
            )

        unit_price, item_currency = resolve_current_unit_price(product, variant)
        item.quantity = payload.quantity
        item.unit_price_snapshot = unit_price
        item.currency = item_currency
        await self._session.flush()
        await self._session.refresh(cart)
        return await self._build_cart_response(cart)

    async def remove_item(
        self,
        item_id: uuid.UUID,
        *,
        user_id: uuid.UUID | None,
        guest_token: str | None,
    ) -> CartResponse:
        """Remove a specific item from the owning active cart."""
        cart = await self._require_existing_active_cart(
            user_id=user_id,
            guest_token=guest_token,
            for_update=True,
        )
        item = await self._repo.get_item_by_id_for_cart(item_id=item_id, cart_id=cart.id)
        if item is None:
            raise NotFoundError("Cart item not found.")

        await self._repo.delete_item(item)
        await self._session.refresh(cart)
        return await self._build_cart_response(cart)

    async def clear_cart(
        self,
        *,
        user_id: uuid.UUID | None,
        guest_token: str | None,
    ) -> CartResponse:
        """Clear all items from the owning active cart."""
        cart = await self._require_existing_active_cart(
            user_id=user_id,
            guest_token=guest_token,
            for_update=True,
        )
        await self._repo.clear_items(cart.id)
        await self._session.refresh(cart)
        return await self._build_cart_response(cart)

    async def merge_guest_cart(
        self,
        *,
        user_id: uuid.UUID,
        guest_token: str,
    ) -> CartMergeResponse:
        """Merge a guest cart into an authenticated customer's active cart idempotently."""
        token_hash = hash_guest_token(guest_token)
        guest_cart = await self._repo.get_by_guest_token_hash(token_hash, for_update=True)
        if guest_cart is None:
            raise UnauthorizedError("Invalid guest cart token.")

        customer_cart, _ = await self._resolve_or_create_active_cart(
            user_id=user_id,
            guest_token=None,
            for_update=True,
        )

        if guest_cart.status == CartStatus.CONVERTED:
            resp = await self._build_cart_response(customer_cart)
            return CartMergeResponse(
                cart=resp,
                merged_item_count=0,
                skipped_items=[],
                already_merged=True,
            )

        now = datetime.now(UTC)
        if guest_cart.status != CartStatus.ACTIVE or _ensure_utc(guest_cart.expires_at) <= now:
            if guest_cart.status == CartStatus.ACTIVE:
                guest_cart.status = CartStatus.EXPIRED
                await self._session.commit()
            raise BadRequestError("Guest cart has expired and cannot be merged.")

        skipped: list[MergeSkippedItem] = []
        merged_count = 0

        for guest_item in list(guest_cart.items):
            product, variant = await self._repo.get_product_and_variant(
                product_id=guest_item.product_id,
                variant_id=guest_item.variant_id,
            )
            if not self._is_item_active(product, variant, guest_item.variant_id):
                skipped.append(
                    MergeSkippedItem(
                        product_id=guest_item.product_id,
                        variant_id=guest_item.variant_id,
                        requested_quantity=guest_item.quantity,
                        merged_quantity=0,
                        reason="Product or variant is no longer active.",
                    )
                )
                continue

            assert product is not None
            unit_price, item_currency = resolve_current_unit_price(product, variant)
            if customer_cart.items and customer_cart.currency != item_currency:
                skipped.append(
                    MergeSkippedItem(
                        product_id=guest_item.product_id,
                        variant_id=guest_item.variant_id,
                        requested_quantity=guest_item.quantity,
                        merged_quantity=0,
                        reason=f"Currency mismatch ({item_currency} != {customer_cart.currency}).",
                    )
                )
                continue

            available = await self._repo.get_available_stock(
                product_id=guest_item.product_id,
                variant_id=guest_item.variant_id,
            )
            existing = await self._repo.get_item_in_cart(
                cart_id=customer_cart.id,
                product_id=guest_item.product_id,
                variant_id=guest_item.variant_id,
            )
            current_qty = existing.quantity if existing is not None else 0
            target_qty = min(current_qty + guest_item.quantity, available)
            added_qty = target_qty - current_qty

            if added_qty <= 0:
                skipped.append(
                    MergeSkippedItem(
                        product_id=guest_item.product_id,
                        variant_id=guest_item.variant_id,
                        requested_quantity=guest_item.quantity,
                        merged_quantity=0,
                        reason="Insufficient available stock.",
                    )
                )
                continue

            if not customer_cart.items:
                customer_cart.currency = item_currency

            if existing is not None:
                existing.quantity = target_qty
                existing.unit_price_snapshot = unit_price
                existing.currency = item_currency
            else:
                await self._repo.add_item(
                    cart_id=customer_cart.id,
                    product_id=guest_item.product_id,
                    variant_id=guest_item.variant_id,
                    quantity=target_qty,
                    unit_price_snapshot=unit_price,
                    currency=item_currency,
                )
            merged_count += 1

            if added_qty < guest_item.quantity:
                skipped.append(
                    MergeSkippedItem(
                        product_id=guest_item.product_id,
                        variant_id=guest_item.variant_id,
                        requested_quantity=guest_item.quantity,
                        merged_quantity=added_qty,
                        reason="Partially merged up to available stock.",
                    )
                )

        guest_cart.status = CartStatus.CONVERTED
        await self._session.flush()
        await self._session.refresh(customer_cart)

        resp = await self._build_cart_response(customer_cart)
        return CartMergeResponse(
            cart=resp,
            merged_item_count=merged_count,
            skipped_items=skipped,
            already_merged=False,
        )

    async def expire_stale_carts(self, *, batch_size: int = 100) -> int:
        """Expire a bounded batch of stale active carts (never touching converted carts)."""
        now = datetime.now(UTC)
        stale_carts = await self._repo.fetch_expired_active_carts_for_update(
            now=now,
            batch_size=batch_size,
        )
        for cart in stale_carts:
            cart.status = CartStatus.EXPIRED
        await self._session.flush()
        return len(stale_carts)

    async def _resolve_or_create_active_cart(
        self,
        *,
        user_id: uuid.UUID | None,
        guest_token: str | None,
        for_update: bool = False,
    ) -> tuple[Cart, str | None]:
        now = datetime.now(UTC)

        if user_id is not None:
            cart = await self._repo.get_active_by_user(user_id, for_update=for_update)
            if cart is not None and _ensure_utc(cart.expires_at) <= now:
                cart.status = CartStatus.EXPIRED
                await self._session.flush()
                cart = None
            if cart is None:
                cart = await self._repo.create_cart(
                    user_id=user_id,
                    guest_token_hash=None,
                    currency="USD",
                    expires_at=now + timedelta(days=CUSTOMER_CART_TTL_DAYS),
                )
            return cart, None

        if guest_token is not None:
            cart = await self._repo.get_by_guest_token_hash(
                hash_guest_token(guest_token),
                for_update=for_update,
            )
            if cart is None:
                raise UnauthorizedError("Invalid guest cart token.")
            if cart.status != CartStatus.ACTIVE:
                raise UnauthorizedError("Guest cart is no longer active.")
            if _ensure_utc(cart.expires_at) <= now:
                cart.status = CartStatus.EXPIRED
                await self._session.commit()
                raise UnauthorizedError("Guest cart has expired.")
            return cart, None

        raw_token = generate_guest_token()
        new_cart = await self._repo.create_cart(
            user_id=None,
            guest_token_hash=hash_guest_token(raw_token),
            currency="USD",
            expires_at=now + timedelta(days=GUEST_CART_TTL_DAYS),
        )
        return new_cart, raw_token

    async def _require_existing_active_cart(
        self,
        *,
        user_id: uuid.UUID | None,
        guest_token: str | None,
        for_update: bool = False,
    ) -> Cart:
        now = datetime.now(UTC)

        if user_id is not None:
            cart = await self._repo.get_active_by_user(user_id, for_update=for_update)
            if cart is None or _ensure_utc(cart.expires_at) <= now:
                raise NotFoundError("Active cart not found.")
            return cart

        if guest_token is None:
            raise UnauthorizedError("Authentication or guest cart token is required.")

        cart = await self._repo.get_by_guest_token_hash(
            hash_guest_token(guest_token),
            for_update=for_update,
        )
        if cart is None:
            raise UnauthorizedError("Invalid guest cart token.")
        if cart.status != CartStatus.ACTIVE or _ensure_utc(cart.expires_at) <= now:
            if cart.status == CartStatus.ACTIVE:
                cart.status = CartStatus.EXPIRED
                await self._session.commit()
            raise UnauthorizedError("Guest cart is expired or inactive.")
        return cart

    async def _validate_purchasable_item(
        self,
        *,
        product_id: uuid.UUID,
        variant_id: uuid.UUID | None,
    ) -> tuple[Product, ProductVariant | None]:
        product, variant = await self._repo.get_product_and_variant(
            product_id=product_id,
            variant_id=variant_id,
        )
        if product is None or product.status != ProductStatus.ACTIVE or not product.is_active:
            raise BadRequestError("Product is not available for purchase.")
        if variant_id is not None and (
            variant is None or variant.product_id != product_id or not variant.is_active
        ):
            raise BadRequestError("Product variant is not available for purchase.")
        return product, variant

    @staticmethod
    def _is_item_active(
        product: Product | None,
        variant: ProductVariant | None,
        expected_variant_id: uuid.UUID | None,
    ) -> bool:
        if product is None or product.status != ProductStatus.ACTIVE or not product.is_active:
            return False
        return expected_variant_id is None or (
            variant is not None and variant.product_id == product.id and variant.is_active
        )

    async def _build_cart_response(
        self,
        cart: Cart,
        *,
        issued_guest_token: str | None = None,
    ) -> CartResponse:
        keys = [(item.product_id, item.variant_id) for item in cart.items]
        stock_map = await self._repo.get_available_stock_map(keys)

        item_responses: list[CartItemResponse] = []
        line_subtotals = []
        has_unavailable = False
        total_qty = 0

        for item in cart.items:
            product = item.product
            variant = item.variant
            is_prod_active = self._is_item_active(product, variant, item.variant_id)
            available_qty = stock_map.get((item.product_id, item.variant_id), 0)
            is_available = is_prod_active and available_qty >= item.quantity
            if not is_available:
                has_unavailable = True

            current_price, _ = resolve_current_unit_price(product, variant)
            price_changed = current_price != item.unit_price_snapshot
            line_sub = calculate_line_subtotal(current_price, item.quantity)
            line_subtotals.append(line_sub)
            total_qty += item.quantity

            item_responses.append(
                CartItemResponse(
                    id=item.id,
                    product_id=item.product_id,
                    variant_id=item.variant_id,
                    product_name=product.name,
                    product_slug=product.slug,
                    variant_name=variant.name if variant is not None else None,
                    quantity=item.quantity,
                    unit_price_snapshot=item.unit_price_snapshot,
                    current_unit_price=current_price,
                    price_changed=price_changed,
                    line_subtotal=line_sub,
                    currency=item.currency,
                    available_quantity=available_qty,
                    is_available=is_available,
                    created_at=item.created_at,
                    updated_at=item.updated_at,
                )
            )

        return CartResponse(
            id=cart.id,
            status=cart.status,
            currency=cart.currency,
            items=item_responses,
            item_count=len(item_responses),
            total_quantity=total_qty,
            subtotal=calculate_cart_subtotal(line_subtotals),
            has_unavailable_items=has_unavailable,
            expires_at=cart.expires_at,
            created_at=cart.created_at,
            updated_at=cart.updated_at,
            issued_guest_token=issued_guest_token,
        )
