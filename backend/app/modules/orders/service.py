"""Business logic for checkout, idempotent order creation, transitions, and cancellation."""

import hashlib
import json
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.core.logging import get_logger
from app.modules.cart.models import CartStatus
from app.modules.cart.pricing import (
    calculate_line_subtotal,
    resolve_current_unit_price,
    validate_currency_consistency,
)
from app.modules.cart.repository import CartRepository
from app.modules.inventory.models import (
    Inventory,
    InventoryTransactionType,
    ReservationStatus,
)
from app.modules.inventory.repository import InventoryRepository
from app.modules.orders.models import (
    FulfillmentStatus,
    Order,
    OrderItem,
    OrderStatus,
    OrderStatusHistory,
    PaymentStatus,
)
from app.modules.orders.pricing import calculate_order_totals
from app.modules.orders.repository import OrderRepository
from app.modules.orders.schemas import (
    AdminOrderListResponse,
    AdminOrderResponse,
    AdminOrderStatusUpdateRequest,
    CheckoutRequest,
    OrderCancelRequest,
    OrderListResponse,
    OrderResponse,
    OrderStatusCount,
    OrderStatusHistoryResponse,
    OrderSummaryResponse,
)
from app.modules.orders.transitions import is_customer_cancellable, validate_order_transition
from app.modules.products.models import ProductStatus

logger = get_logger(__name__)

DEFAULT_RESERVATION_TTL_MINUTES = 30
DEFAULT_PENDING_ORDER_EXPIRATION_HOURS = 24


def compute_checkout_fingerprint(payload: CheckoutRequest) -> str:
    """Compute a deterministic SHA-256 fingerprint of the checkout payload."""
    billing = payload.billing_address or payload.shipping_address
    canonical: dict[str, Any] = {
        "shipping_address": payload.shipping_address.model_dump(mode="json"),
        "billing_address": billing.model_dump(mode="json"),
        "shipping_method": payload.shipping_method.strip().lower(),
        "customer_notes": payload.customer_notes,
    }
    encoded = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def generate_order_number() -> str:
    """Generate a unique human-readable order identifier."""
    date_part = datetime.now(UTC).strftime("%Y%m%d")
    random_part = secrets.token_hex(4).upper()
    return f"ORD-{date_part}-{random_part}"


class OrderService:
    """Transactional order management and checkout orchestrator."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._orders = OrderRepository(session)
        self._carts = CartRepository(session)
        self._inventory = InventoryRepository(session)

    async def checkout(
        self,
        *,
        user_id: uuid.UUID,
        payload: CheckoutRequest,
    ) -> tuple[OrderResponse, bool]:
        """Convert the user's active cart into an order with atomic stock reservation.

        Returns ``(order_response, created)`` where ``created`` is ``False`` when an
        idempotent replay returns an existing order.
        """
        fingerprint = compute_checkout_fingerprint(payload)
        existing = await self._orders.get_by_idempotency_key(
            user_id,
            payload.idempotency_key,
            for_update=True,
        )
        if existing is not None:
            if existing.request_fingerprint != fingerprint:
                raise ConflictError(
                    "Idempotency key was already used with a different checkout payload."
                )
            return OrderResponse.model_validate(existing), False

        cart = await self._carts.get_active_by_user(user_id, for_update=True)
        if cart is None or not cart.items:
            raise BadRequestError("Active cart is empty.")

        now = datetime.now(UTC)
        if cart.expires_at <= now:
            raise BadRequestError("Active cart has expired.")

        validated_items: list[dict[str, Any]] = []
        candidate_inventories_by_item: dict[uuid.UUID, list[Inventory]] = {}
        all_inventory_ids: list[uuid.UUID] = []

        for item in cart.items:
            product = item.product
            variant = item.variant
            if (
                product is None
                or product.status != ProductStatus.ACTIVE
                or not product.is_active
            ):
                raise BadRequestError("One or more cart products are no longer available.")
            if item.variant_id is not None and (
                variant is None or variant.product_id != product.id or not variant.is_active
            ):
                raise BadRequestError("One or more cart product variants are no longer available.")

            unit_price, item_currency = resolve_current_unit_price(product, variant)
            validate_currency_consistency(
                cart_currency=cart.currency,
                item_currency=item_currency,
            )
            line_subtotal = calculate_line_subtotal(unit_price, item.quantity)

            candidates = await self._inventory.get_by_product(
                item.product_id,
                variant_id=item.variant_id,
            )
            if item.variant_id is None:
                candidates = [inv for inv in candidates if inv.variant_id is None]

            candidate_inventories_by_item[item.id] = candidates
            all_inventory_ids.extend(inv.id for inv in candidates)

            validated_items.append(
                {
                    "cart_item": item,
                    "product": product,
                    "variant": variant,
                    "unit_price": unit_price,
                    "item_currency": item_currency,
                    "line_subtotal": line_subtotal,
                }
            )

        locked_inventories = await self._inventory.get_many_for_update(all_inventory_ids)

        allocations: list[tuple[Inventory, int]] = []
        subtotal = Decimal("0.00")
        for entry in validated_items:
            item = entry["cart_item"]
            product = entry["product"]
            subtotal += entry["line_subtotal"]

            remaining = item.quantity
            total_available = 0
            for candidate in candidate_inventories_by_item[item.id]:
                locked_inv = locked_inventories.get(candidate.id)
                if locked_inv is None:
                    continue
                available = locked_inv.on_hand_quantity - locked_inv.reserved_quantity
                if available <= 0:
                    continue
                total_available += available
                if remaining > 0:
                    take = min(remaining, available)
                    allocations.append((locked_inv, take))
                    remaining -= take

            if remaining > 0:
                raise ConflictError(
                    f"Insufficient stock for '{product.name}' "
                    f"(requested={item.quantity}, available={total_available})."
                )

        resolved_method, totals = calculate_order_totals(
            subtotal=subtotal,
            currency=cart.currency,
            shipping_method=payload.shipping_method,
        )

        billing_address = payload.billing_address or payload.shipping_address
        order_number = generate_order_number()
        reservation_expires_at = now + timedelta(minutes=DEFAULT_RESERVATION_TTL_MINUTES)

        order = Order(
            order_number=order_number,
            user_id=user_id,
            status=OrderStatus.PENDING,
            payment_status=PaymentStatus.PENDING,
            fulfillment_status=FulfillmentStatus.UNFULFILLED,
            currency=totals.currency,
            subtotal=totals.subtotal,
            discount_amount=totals.discount_amount,
            tax_amount=totals.tax_amount,
            shipping_amount=totals.shipping_amount,
            total_amount=totals.total_amount,
            shipping_address_snapshot=payload.shipping_address.model_dump(mode="json"),
            billing_address_snapshot=billing_address.model_dump(mode="json"),
            shipping_method=resolved_method,
            customer_notes=payload.customer_notes,
            idempotency_key=payload.idempotency_key,
            request_fingerprint=fingerprint,
            refund_required=False,
        )

        for entry in validated_items:
            item = entry["cart_item"]
            product = entry["product"]
            variant = entry["variant"]
            order.items.append(
                OrderItem(
                    product_id=product.id,
                    variant_id=variant.id if variant is not None else None,
                    product_name_snapshot=product.name,
                    sku_snapshot=variant.sku if variant is not None else product.sku,
                    variant_name_snapshot=variant.name if variant is not None else None,
                    unit_price=entry["unit_price"],
                    quantity=item.quantity,
                    line_subtotal=entry["line_subtotal"],
                    currency=entry["item_currency"],
                    product_metadata_snapshot=dict(product.metadata_json or {}),
                )
            )

        order.status_history.append(
            OrderStatusHistory(
                previous_status=None,
                new_status=OrderStatus.PENDING,
                reason="Order created via checkout",
                notes=None,
                changed_by=user_id,
            )
        )

        try:
            async with self._session.begin_nested():
                await self._orders.add_order(order)
                for locked_inv, qty in allocations:
                    locked_inv.reserved_quantity += qty
                    await self._inventory.add_reservation(
                        inventory_id=locked_inv.id,
                        order_id=order.id,
                        reservation_reference=f"{order.order_number}:{locked_inv.warehouse_code}",
                        quantity=qty,
                        expires_at=reservation_expires_at,
                    )
                    await self._inventory.add_transaction(
                        inventory_id=locked_inv.id,
                        transaction_type=InventoryTransactionType.STOCK_RESERVED,
                        quantity=qty,
                        reference_type="order",
                        reference_id=str(order.id),
                        idempotency_key=f"order:{order.id}:reserve:{locked_inv.id}",
                        reason="Reserved during checkout",
                        notes=None,
                        performed_by=user_id,
                    )
                cart.status = CartStatus.CONVERTED
                await self._session.flush()
        except IntegrityError as exc:
            existing_after_race = await self._orders.get_by_idempotency_key(
                user_id,
                payload.idempotency_key,
            )
            if existing_after_race is not None:
                if existing_after_race.request_fingerprint != fingerprint:
                    raise ConflictError(
                        "Idempotency key was already used with a different checkout payload."
                    ) from exc
                return OrderResponse.model_validate(existing_after_race), False
            raise

        await self._session.commit()
        created_order = await self._orders.get_by_id(order.id)
        if created_order is None:
            raise NotFoundError("Order could not be loaded after creation.")
        logger.info(
            "order.checkout_completed",
            order_id=str(created_order.id),
            order_number=created_order.order_number,
            user_id=str(user_id),
            total_amount=str(created_order.total_amount),
        )
        return OrderResponse.model_validate(created_order), True

    async def list_customer_orders(
        self,
        *,
        user_id: uuid.UUID,
        status: OrderStatus | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> OrderListResponse:
        """Return paginated orders belonging to the authenticated customer."""
        orders, total = await self._orders.list_for_user(
            user_id,
            status=status.value if status is not None else None,
            limit=limit,
            offset=offset,
        )
        return OrderListResponse(
            items=[OrderResponse.model_validate(order) for order in orders],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def get_customer_order(
        self,
        *,
        order_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> OrderResponse:
        """Fetch a specific order owned by the authenticated customer."""
        order = await self._orders.get_by_id_for_user(order_id, user_id)
        if order is None:
            raise NotFoundError("Order not found.")
        return OrderResponse.model_validate(order)

    async def get_customer_order_by_number(
        self,
        *,
        order_number: str,
        user_id: uuid.UUID,
    ) -> OrderResponse:
        """Fetch a specific order by human-readable order number for the customer."""
        order = await self._orders.get_by_order_number_for_user(order_number.strip(), user_id)
        if order is None:
            raise NotFoundError("Order not found.")
        return OrderResponse.model_validate(order)

    async def get_customer_order_history(
        self,
        *,
        order_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> list[OrderStatusHistoryResponse]:
        """Return audit status history for a customer's order."""
        order = await self._orders.get_by_id_for_user(order_id, user_id)
        if order is None:
            raise NotFoundError("Order not found.")
        return [
            OrderStatusHistoryResponse.model_validate(entry) for entry in order.status_history
        ]

    async def cancel_customer_order(
        self,
        *,
        order_id: uuid.UUID,
        user_id: uuid.UUID,
        payload: OrderCancelRequest,
    ) -> OrderResponse:
        """Cancel a customer order if it is still in a customer-cancellable state."""
        order = await self._orders.get_by_id_for_user(order_id, user_id, for_update=True)
        if order is None:
            raise NotFoundError("Order not found.")

        updated = await self._cancel_order_locked(
            order=order,
            actor_id=user_id,
            is_admin=False,
            reason=payload.reason,
            notes=payload.notes,
        )
        await self._session.commit()
        reloaded = await self._orders.get_by_id(updated.id)
        if reloaded is None:
            raise NotFoundError("Order not found after cancellation.")
        return OrderResponse.model_validate(reloaded)

    async def list_admin_orders(
        self,
        *,
        status: OrderStatus | None = None,
        payment_status: PaymentStatus | None = None,
        fulfillment_status: FulfillmentStatus | None = None,
        user_id: uuid.UUID | None = None,
        order_number: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> AdminOrderListResponse:
        """List paginated orders for administrators with optional filters."""
        orders, total = await self._orders.list_admin(
            status=status.value if status is not None else None,
            payment_status=payment_status.value if payment_status is not None else None,
            fulfillment_status=(
                fulfillment_status.value if fulfillment_status is not None else None
            ),
            user_id=user_id,
            order_number=order_number.strip() if order_number else None,
            limit=limit,
            offset=offset,
        )
        return AdminOrderListResponse(
            items=[AdminOrderResponse.model_validate(order) for order in orders],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def get_admin_order(self, *, order_id: uuid.UUID) -> AdminOrderResponse:
        """Fetch full order details including audit history for administrators."""
        order = await self._orders.get_by_id(order_id)
        if order is None:
            raise NotFoundError("Order not found.")
        return AdminOrderResponse.model_validate(order)

    async def get_admin_summary(self) -> OrderSummaryResponse:
        """Return operational counts and gross totals grouped by status."""
        summary = await self._orders.get_admin_summary()
        return OrderSummaryResponse(
            total_orders=summary["total_orders"],
            total_revenue=summary["total_revenue"],
            pending_orders=summary["pending_orders"],
            cancelled_orders=summary["cancelled_orders"],
            refund_required_orders=summary["refund_required_orders"],
            by_status=[OrderStatusCount(**row) for row in summary["by_status"]],
        )

    async def transition_order_status(
        self,
        *,
        order_id: uuid.UUID,
        actor_id: uuid.UUID,
        payload: AdminOrderStatusUpdateRequest,
    ) -> AdminOrderResponse:
        """Transition an order's lifecycle status as an administrator."""
        order = await self._orders.get_by_id(order_id, for_update=True)
        if order is None:
            raise NotFoundError("Order not found.")

        if payload.status == OrderStatus.CANCELLED:
            await self._cancel_order_locked(
                order=order,
                actor_id=actor_id,
                is_admin=True,
                reason=payload.reason,
                notes=payload.notes,
            )
        else:
            target = validate_order_transition(order.status, payload.status)
            previous_status = order.status
            order.status = target
            now = datetime.now(UTC)

            if target == OrderStatus.CONFIRMED and order.confirmed_at is None:
                order.confirmed_at = now
            elif target == OrderStatus.DELIVERED:
                order.fulfillment_status = FulfillmentStatus.FULFILLED

            if payload.payment_status is not None:
                order.payment_status = payload.payment_status
            if payload.fulfillment_status is not None:
                order.fulfillment_status = payload.fulfillment_status

            await self._orders.add_status_history(
                OrderStatusHistory(
                    order_id=order.id,
                    previous_status=previous_status,
                    new_status=target.value,
                    reason=payload.reason or f"Status transitioned to {target.value}",
                    notes=payload.notes,
                    changed_by=actor_id,
                )
            )
            await self._orders.save(order)

        await self._session.commit()
        reloaded = await self._orders.get_by_id(order.id)
        if reloaded is None:
            raise NotFoundError("Order not found after status update.")
        return AdminOrderResponse.model_validate(reloaded)

    async def expire_pending_orders(
        self,
        *,
        older_than_hours: int = DEFAULT_PENDING_ORDER_EXPIRATION_HOURS,
        batch_size: int = 100,
    ) -> int:
        """Expire stale pending orders and release their active inventory reservations."""
        cutoff = datetime.now(UTC) - timedelta(hours=older_than_hours)
        stale_orders = await self._orders.list_stale_pending_orders(cutoff, limit=batch_size)
        if not stale_orders:
            return 0

        expired_count = 0
        for order in stale_orders:
            await self._cancel_order_locked(
                order=order,
                actor_id=None,
                is_admin=True,
                reason="Pending order expired automatically",
                notes=f"Exceeded {older_than_hours}h pending window",
            )
            expired_count += 1

        await self._session.commit()
        logger.info("order.stale_pending_expired", count=expired_count)
        return expired_count

    async def _cancel_order_locked(
        self,
        *,
        order: Order,
        actor_id: uuid.UUID | None,
        is_admin: bool,
        reason: str | None,
        notes: str | None,
    ) -> Order:
        """Cancel a locked order, release active reservations, and record audit history."""
        if not is_admin and not is_customer_cancellable(order.status):
            raise ConflictError(
                f"Orders in '{order.status}' status cannot be cancelled by customer."
            )

        validate_order_transition(order.status, OrderStatus.CANCELLED)

        now = datetime.now(UTC)
        active_reservations = await self._orders.get_active_reservations_for_order(
            order.id,
            for_update=True,
        )
        if active_reservations:
            locked_inventories = await self._inventory.get_many_for_update(
                [res.inventory_id for res in active_reservations]
            )
            for res in active_reservations:
                inv = locked_inventories.get(res.inventory_id)
                if inv is not None:
                    inv.reserved_quantity = max(0, inv.reserved_quantity - res.quantity)
                    await self._inventory.add_transaction(
                        inventory_id=inv.id,
                        transaction_type=InventoryTransactionType.STOCK_RELEASED,
                        quantity=res.quantity,
                        reference_type="order",
                        reference_id=str(order.id),
                        idempotency_key=f"order:{order.id}:cancel:{res.id}",
                        reason=reason or "Order cancelled",
                        notes=notes,
                        performed_by=actor_id,
                    )
                res.status = ReservationStatus.CANCELLED

        previous_status = order.status
        order.status = OrderStatus.CANCELLED
        order.fulfillment_status = FulfillmentStatus.CANCELLED
        order.cancelled_at = now
        if order.payment_status in {PaymentStatus.PAID, PaymentStatus.AUTHORIZED}:
            order.refund_required = True

        await self._orders.add_status_history(
            OrderStatusHistory(
                order_id=order.id,
                previous_status=previous_status,
                new_status=OrderStatus.CANCELLED,
                reason=reason or "Order cancelled",
                notes=notes,
                changed_by=actor_id,
            )
        )
        return await self._orders.save(order)
