"""Business logic for shipment creation, packing, dispatch, tracking, and fulfillment sync."""

import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    BadRequestError,
    ConflictError,
    NotFoundError,
    ServiceUnavailableError,
)
from app.core.logging import get_logger
from app.modules.orders.models import (
    FulfillmentStatus,
    OrderStatus,
    OrderStatusHistory,
    PaymentStatus,
)
from app.modules.orders.repository import OrderRepository
from app.modules.shipping.models import (
    Shipment,
    ShipmentItem,
    ShipmentStatus,
    ShipmentTrackingEvent,
    TrackingEventSource,
)
from app.modules.shipping.providers.base import (
    CarrierRejectedError,
    CarrierTimeoutError,
    CarrierUnavailableError,
    ShippingProvider,
)
from app.modules.shipping.repository import ShippingRepository
from app.modules.shipping.schemas import (
    AdminShipmentListResponse,
    AdminShipmentResponse,
    CustomerShipmentResponse,
    CustomerTrackingEventResponse,
    InternalTrackingEventCreateRequest,
    ShipmentCancelRequest,
    ShipmentCreateRequest,
    ShipmentStatusCount,
    ShipmentSummaryResponse,
)
from app.modules.shipping.transitions import (
    ACTIVE_FULFILLMENT_STATUSES,
    CANCELLABLE_SHIPMENT_STATUSES,
    parse_shipment_status,
    validate_shipment_transition,
)

logger = get_logger(__name__)

_REQUIRED_ADDRESS_FIELDS = ("full_name", "line1", "city", "state", "postal_code", "country")
_ELIGIBLE_PAYMENT_STATUSES = frozenset({PaymentStatus.PAID, PaymentStatus.AUTHORIZED})


def generate_shipment_number() -> str:
    """Generate a unique human-readable shipment identifier."""
    date_part = datetime.now(UTC).strftime("%Y%m%d")
    return f"SHP-{date_part}-{secrets.token_hex(4).upper()}"


def validate_address_snapshot(snapshot: dict[str, Any] | None) -> dict[str, Any]:
    """Ensure the order's shipping address snapshot contains all required fields."""
    if not isinstance(snapshot, dict):
        raise BadRequestError("Order shipping address snapshot is missing.")
    missing = [
        field
        for field in _REQUIRED_ADDRESS_FIELDS
        if not isinstance(snapshot.get(field), str) or not str(snapshot.get(field)).strip()
    ]
    if missing:
        raise BadRequestError(
            f"Order shipping address snapshot is missing required fields: {', '.join(missing)}."
        )
    return dict(snapshot)


def validate_safe_tracking_url(url: str | None) -> str | None:
    """Allow only HTTPS/HTTP tracking URLs."""
    if url is None:
        return None
    cleaned = url.strip()
    if not cleaned.startswith(("https://", "http://")):
        raise BadRequestError("Tracking URL must use http:// or https://.")
    return cleaned


class ShippingService:
    """Transactional shipping, fulfillment, and tracking orchestrator."""

    def __init__(self, session: AsyncSession, provider: ShippingProvider) -> None:
        self._session = session
        self._provider = provider
        self._shipments = ShippingRepository(session)
        self._orders = OrderRepository(session)

    async def create_shipment(
        self,
        *,
        payload: ShipmentCreateRequest,
        actor_id: uuid.UUID,
    ) -> AdminShipmentResponse:
        """Create a full or partial shipment after locking the parent order."""
        order = await self._orders.get_by_id(payload.order_id, for_update=True)
        if order is None:
            raise NotFoundError("Order not found.")
        if order.status == OrderStatus.CANCELLED:
            raise ConflictError("Cannot create a shipment for a cancelled order.")
        if order.payment_status not in _ELIGIBLE_PAYMENT_STATUSES:
            raise ConflictError(
                "Order payment must be authorized or paid before creating a shipment."
            )

        address_snapshot = validate_address_snapshot(order.shipping_address_snapshot)
        carrier = await self._shipments.get_carrier_by_code(payload.carrier_code)
        if carrier is None or not carrier.is_active:
            raise BadRequestError(f"Shipping carrier '{payload.carrier_code}' is not active.")

        order_items_by_id = {item.id: item for item in order.items}
        already_allocated = await self._shipments.get_allocated_quantities_for_order(order.id)

        seen_item_ids: set[uuid.UUID] = set()
        shipment_items: list[ShipmentItem] = []
        for req_item in payload.items:
            if req_item.order_item_id in seen_item_ids:
                raise BadRequestError("Duplicate order_item_id in shipment request.")
            seen_item_ids.add(req_item.order_item_id)

            order_item = order_items_by_id.get(req_item.order_item_id)
            if order_item is None:
                raise BadRequestError(
                    f"Order item '{req_item.order_item_id}' does not belong to order '{order.id}'."
                )

            used = already_allocated.get(order_item.id, 0)
            remaining = order_item.quantity - used
            if req_item.quantity > remaining:
                raise ConflictError(
                    f"Requested shipment quantity ({req_item.quantity}) exceeds remaining "
                    f"unfulfilled quantity ({remaining}) for order item '{order_item.id}'."
                )
            shipment_items.append(
                ShipmentItem(
                    order_item_id=order_item.id,
                    quantity=req_item.quantity,
                )
            )

        shipping_method = (payload.shipping_method or order.shipping_method or "standard").strip()
        shipment = Shipment(
            shipment_number=generate_shipment_number(),
            order_id=order.id,
            carrier_code=carrier.code,
            shipping_method=shipping_method,
            status=ShipmentStatus.PENDING,
            shipping_address_snapshot=address_snapshot,
            items=shipment_items,
            tracking_events=[
                ShipmentTrackingEvent(
                    event_code="SHIPMENT_CREATED",
                    status=ShipmentStatus.PENDING,
                    description="Shipment created and awaiting packing.",
                    location=None,
                    event_timestamp=datetime.now(UTC),
                    source=TrackingEventSource.INTERNAL,
                    actor_id=actor_id,
                )
            ],
        )

        await self._shipments.add_shipment(shipment)
        await self._session.commit()
        created = await self._shipments.get_by_id(shipment.id)
        if created is None:
            raise NotFoundError("Shipment not found after creation.")
        logger.info(
            "shipping.shipment_created",
            shipment_id=str(created.id),
            shipment_number=created.shipment_number,
            order_id=str(order.id),
            carrier_code=created.carrier_code,
        )
        return AdminShipmentResponse.model_validate(created)

    async def pack_shipment(
        self,
        *,
        shipment_id: uuid.UUID,
        actor_id: uuid.UUID,
    ) -> AdminShipmentResponse:
        """Mark a pending or ready_to_ship shipment as packed."""
        shipment = await self._shipments.get_by_id(shipment_id, for_update=True)
        if shipment is None:
            raise NotFoundError("Shipment not found.")

        validate_shipment_transition(shipment.status, ShipmentStatus.PACKED)
        shipment.status = ShipmentStatus.PACKED
        await self._shipments.add_tracking_event(
            ShipmentTrackingEvent(
                shipment_id=shipment.id,
                event_code="SHIPMENT_PACKED",
                status=ShipmentStatus.PACKED,
                description="Shipment packed and ready for carrier pickup.",
                location=None,
                event_timestamp=datetime.now(UTC),
                source=TrackingEventSource.INTERNAL,
                actor_id=actor_id,
            )
        )
        await self._shipments.save(shipment)
        await self._session.commit()
        reloaded = await self._shipments.get_by_id(shipment.id)
        if reloaded is None:
            raise NotFoundError("Shipment not found after packing.")
        return AdminShipmentResponse.model_validate(reloaded)

    async def dispatch_shipment(
        self,
        *,
        shipment_id: uuid.UUID,
        actor_id: uuid.UUID,
    ) -> AdminShipmentResponse:
        """Dispatch a packed shipment via the configured carrier adapter and sync fulfillment."""
        shipment = await self._shipments.get_by_id(shipment_id, for_update=True)
        if shipment is None:
            raise NotFoundError("Shipment not found.")

        validate_shipment_transition(shipment.status, ShipmentStatus.DISPATCHED)
        addr = validate_address_snapshot(shipment.shipping_address_snapshot)

        try:
            carrier_res = await self._provider.create_shipment(
                shipment_number=shipment.shipment_number,
                shipping_method=shipment.shipping_method,
                destination_postal_code=str(addr["postal_code"]),
                destination_country=str(addr["country"]),
            )
        except (CarrierTimeoutError, CarrierUnavailableError) as exc:
            raise ServiceUnavailableError(
                "Shipping carrier is temporarily unavailable. Please retry dispatch."
            ) from exc
        except CarrierRejectedError as exc:
            raise BadRequestError(str(exc)) from exc

        now = datetime.now(UTC)
        shipment.carrier_shipment_id = carrier_res.carrier_shipment_id
        shipment.tracking_number = carrier_res.tracking_number
        shipment.tracking_url = validate_safe_tracking_url(carrier_res.tracking_url)
        shipment.estimated_delivery_at = carrier_res.estimated_delivery_at
        shipment.shipped_at = now
        shipment.status = ShipmentStatus.DISPATCHED

        await self._shipments.add_tracking_event(
            ShipmentTrackingEvent(
                shipment_id=shipment.id,
                event_code="SHIPMENT_DISPATCHED",
                status=ShipmentStatus.DISPATCHED,
                description=f"Dispatched via {shipment.carrier_code} ({shipment.tracking_number}).",
                location=None,
                event_timestamp=now,
                source=TrackingEventSource.INTERNAL,
                actor_id=actor_id,
            )
        )
        await self._shipments.save(shipment)
        await self.recalculate_order_fulfillment(order_id=shipment.order_id, actor_id=actor_id)
        await self._session.commit()

        reloaded = await self._shipments.get_by_id(shipment.id)
        if reloaded is None:
            raise NotFoundError("Shipment not found after dispatch.")
        return AdminShipmentResponse.model_validate(reloaded)

    async def cancel_shipment(
        self,
        *,
        shipment_id: uuid.UUID,
        actor_id: uuid.UUID,
        payload: ShipmentCancelRequest,
    ) -> AdminShipmentResponse:
        """Cancel an eligible pre-dispatch shipment."""
        shipment = await self._shipments.get_by_id(shipment_id, for_update=True)
        if shipment is None:
            raise NotFoundError("Shipment not found.")

        current = parse_shipment_status(shipment.status)
        if current not in CANCELLABLE_SHIPMENT_STATUSES:
            raise ConflictError(
                f"Shipments in '{current.value}' status cannot be cancelled."
            )

        validate_shipment_transition(current, ShipmentStatus.CANCELLED)

        if shipment.carrier_shipment_id:
            try:
                await self._provider.cancel_shipment(
                    carrier_shipment_id=shipment.carrier_shipment_id
                )
            except (CarrierTimeoutError, CarrierUnavailableError) as exc:
                raise ServiceUnavailableError(
                    "Carrier unavailable while cancelling shipment."
                ) from exc
            except CarrierRejectedError as exc:
                raise BadRequestError(str(exc)) from exc

        now = datetime.now(UTC)
        shipment.status = ShipmentStatus.CANCELLED
        shipment.cancelled_at = now
        await self._shipments.add_tracking_event(
            ShipmentTrackingEvent(
                shipment_id=shipment.id,
                event_code="SHIPMENT_CANCELLED",
                status=ShipmentStatus.CANCELLED,
                description=payload.reason or "Shipment cancelled by administrator.",
                location=None,
                event_timestamp=now,
                source=TrackingEventSource.INTERNAL,
                actor_id=actor_id,
            )
        )
        await self._shipments.save(shipment)
        await self.recalculate_order_fulfillment(order_id=shipment.order_id, actor_id=actor_id)
        await self._session.commit()

        reloaded = await self._shipments.get_by_id(shipment.id)
        if reloaded is None:
            raise NotFoundError("Shipment not found after cancellation.")
        return AdminShipmentResponse.model_validate(reloaded)

    async def record_internal_event(
        self,
        *,
        shipment_id: uuid.UUID,
        actor_id: uuid.UUID,
        payload: InternalTrackingEventCreateRequest,
    ) -> AdminShipmentResponse:
        """Record an authorized internal tracking event and transition shipment status."""
        shipment = await self._shipments.get_by_id(shipment_id, for_update=True)
        if shipment is None:
            raise NotFoundError("Shipment not found.")

        target = validate_shipment_transition(shipment.status, payload.status)
        now = payload.event_timestamp or datetime.now(UTC)
        shipment.status = target.value
        if target == ShipmentStatus.DISPATCHED and shipment.shipped_at is None:
            shipment.shipped_at = now
        elif target == ShipmentStatus.DELIVERED:
            shipment.delivered_at = now
        elif target == ShipmentStatus.CANCELLED:
            shipment.cancelled_at = now

        await self._shipments.add_tracking_event(
            ShipmentTrackingEvent(
                shipment_id=shipment.id,
                event_code=payload.event_code.strip().upper(),
                status=target.value,
                description=payload.description.strip(),
                location=payload.location.strip() if payload.location else None,
                event_timestamp=now,
                source=TrackingEventSource.INTERNAL,
                actor_id=actor_id,
            )
        )
        await self._shipments.save(shipment)
        await self.recalculate_order_fulfillment(order_id=shipment.order_id, actor_id=actor_id)
        await self._session.commit()

        reloaded = await self._shipments.get_by_id(shipment.id)
        if reloaded is None:
            raise NotFoundError("Shipment not found after event update.")
        return AdminShipmentResponse.model_validate(reloaded)

    async def recalculate_order_fulfillment(
        self,
        *,
        order_id: uuid.UUID,
        actor_id: uuid.UUID | None,
    ) -> None:
        """Recalculate Order.fulfillment_status (and delivered status) from shipment quantities."""
        order = await self._orders.get_by_id(order_id, for_update=True)
        if order is None or order.status == OrderStatus.CANCELLED:
            return

        total_ordered = sum(item.quantity for item in order.items)
        if total_ordered <= 0:
            return

        shipments = await self._shipments.list_for_order(order_id)
        active_shipped_units = 0
        delivered_units = 0

        for shp in shipments:
            shp_qty = sum(item.quantity for item in shp.items)
            shp_status = parse_shipment_status(shp.status)
            if shp_status in ACTIVE_FULFILLMENT_STATUSES:
                active_shipped_units += shp_qty
            if shp_status == ShipmentStatus.DELIVERED:
                delivered_units += shp_qty

        if active_shipped_units == 0:
            order.fulfillment_status = FulfillmentStatus.UNFULFILLED
        elif active_shipped_units < total_ordered:
            order.fulfillment_status = FulfillmentStatus.PARTIALLY_FULFILLED
        else:
            order.fulfillment_status = FulfillmentStatus.FULFILLED

        if delivered_units >= total_ordered and order.status != OrderStatus.DELIVERED:
            prev_status = order.status
            order.status = OrderStatus.DELIVERED
            await self._orders.add_status_history(
                OrderStatusHistory(
                    order_id=order.id,
                    previous_status=prev_status,
                    new_status=OrderStatus.DELIVERED,
                    reason="All order items delivered",
                    changed_by=actor_id,
                )
            )
        elif (
            active_shipped_units > 0
            and order.status in {OrderStatus.CONFIRMED, OrderStatus.PROCESSING}
        ):
            prev_status = order.status
            order.status = OrderStatus.SHIPPED
            await self._orders.add_status_history(
                OrderStatusHistory(
                    order_id=order.id,
                    previous_status=prev_status,
                    new_status=OrderStatus.SHIPPED,
                    reason="Shipment dispatched",
                    changed_by=actor_id,
                )
            )

        await self._orders.save(order)

    async def list_customer_order_shipments(
        self,
        *,
        order_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> list[CustomerShipmentResponse]:
        """List shipments for an order owned by the authenticated customer."""
        order = await self._orders.get_by_id_for_user(order_id, user_id)
        if order is None:
            raise NotFoundError("Order not found.")
        shipments = await self._shipments.list_for_order(order_id)
        return [CustomerShipmentResponse.model_validate(s) for s in shipments]

    async def get_customer_shipment(
        self,
        *,
        shipment_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> CustomerShipmentResponse:
        """Retrieve customer-safe shipment details with ownership verification."""
        shipment = await self._shipments.get_by_id_for_user(shipment_id, user_id)
        if shipment is None:
            raise NotFoundError("Shipment not found.")
        return CustomerShipmentResponse.model_validate(shipment)

    async def get_customer_tracking(
        self,
        *,
        shipment_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> list[CustomerTrackingEventResponse]:
        """Retrieve customer-safe tracking timeline for an owned shipment."""
        shipment = await self._shipments.get_by_id_for_user(shipment_id, user_id)
        if shipment is None:
            raise NotFoundError("Shipment not found.")
        return [
            CustomerTrackingEventResponse.model_validate(ev)
            for ev in shipment.tracking_events
        ]

    async def list_admin_shipments(
        self,
        *,
        order_id: uuid.UUID | None = None,
        status: ShipmentStatus | None = None,
        carrier_code: str | None = None,
        tracking_number: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> AdminShipmentListResponse:
        """List paginated shipments for authorized staff."""
        items, total = await self._shipments.list_admin(
            order_id=order_id,
            status=status.value if status is not None else None,
            carrier_code=carrier_code,
            tracking_number=tracking_number,
            limit=limit,
            offset=offset,
        )
        return AdminShipmentListResponse(
            items=[AdminShipmentResponse.model_validate(s) for s in items],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def get_admin_shipment(self, *, shipment_id: uuid.UUID) -> AdminShipmentResponse:
        """Fetch full shipment details for authorized staff."""
        shipment = await self._shipments.get_by_id(shipment_id)
        if shipment is None:
            raise NotFoundError("Shipment not found.")
        return AdminShipmentResponse.model_validate(shipment)

    async def get_admin_summary(self) -> ShipmentSummaryResponse:
        """Return shipment counts grouped by status."""
        summary = await self._shipments.get_summary()
        return ShipmentSummaryResponse(
            total_shipments=summary["total_shipments"],
            by_status=[ShipmentStatusCount(**row) for row in summary["by_status"]],
        )

    async def detect_stale_shipments(
        self,
        *,
        stale_hours: int = 72,
        batch_size: int = 100,
    ) -> int:
        """Identify stale in-transit shipments in bounded batches for monitoring."""
        cutoff = datetime.now(UTC) - timedelta(hours=stale_hours)
        stale = await self._shipments.list_stale_active_shipments(cutoff, limit=batch_size)
        if stale:
            logger.warning(
                "shipping.stale_shipments_detected",
                count=len(stale),
                stale_hours=stale_hours,
            )
        return len(stale)
