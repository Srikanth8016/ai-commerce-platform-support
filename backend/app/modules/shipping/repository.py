"""Async repository for carriers, shipments, items, tracking events, and webhooks."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.orders.models import Order
from app.modules.shipping.models import (
    Shipment,
    ShipmentItem,
    ShipmentStatus,
    ShipmentTrackingEvent,
    ShippingCarrier,
    ShippingWebhookEvent,
)


class ShippingRepository:
    """Database access layer for shipping entities."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_carrier_by_code(self, code: str) -> ShippingCarrier | None:
        """Fetch a registered shipping carrier by code."""
        stmt = select(ShippingCarrier).where(ShippingCarrier.code == code.strip().lower())
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_by_id(
        self,
        shipment_id: uuid.UUID,
        *,
        for_update: bool = False,
    ) -> Shipment | None:
        """Fetch a shipment by ID with items and tracking events."""
        stmt = (
            select(Shipment)
            .options(
                selectinload(Shipment.items),
                selectinload(Shipment.tracking_events),
            )
            .where(Shipment.id == shipment_id)
        )
        if for_update:
            stmt = stmt.with_for_update()
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_by_id_for_user(
        self,
        shipment_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> Shipment | None:
        """Fetch a shipment owned by a customer via its parent Order."""
        stmt = (
            select(Shipment)
            .join(Order, Shipment.order_id == Order.id)
            .options(
                selectinload(Shipment.items),
                selectinload(Shipment.tracking_events),
            )
            .where(Shipment.id == shipment_id, Order.user_id == user_id)
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_by_carrier_ref(
        self,
        carrier_code: str,
        *,
        carrier_shipment_id: str | None = None,
        tracking_number: str | None = None,
        for_update: bool = False,
    ) -> Shipment | None:
        """Locate a shipment by carrier_shipment_id or tracking_number."""
        conditions: list[Any] = [Shipment.carrier_code == carrier_code]
        if carrier_shipment_id is not None:
            conditions.append(Shipment.carrier_shipment_id == carrier_shipment_id)
        elif tracking_number is not None:
            conditions.append(Shipment.tracking_number == tracking_number)
        else:
            return None

        stmt = (
            select(Shipment)
            .options(
                selectinload(Shipment.items),
                selectinload(Shipment.tracking_events),
            )
            .where(*conditions)
        )
        if for_update:
            stmt = stmt.with_for_update()
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def list_for_order(self, order_id: uuid.UUID) -> list[Shipment]:
        """List all shipments belonging to an order."""
        stmt = (
            select(Shipment)
            .options(
                selectinload(Shipment.items),
                selectinload(Shipment.tracking_events),
            )
            .where(Shipment.order_id == order_id)
            .order_by(Shipment.created_at.asc())
        )
        return list((await self._session.execute(stmt)).scalars().unique().all())

    async def list_admin(
        self,
        *,
        order_id: uuid.UUID | None = None,
        status: str | None = None,
        carrier_code: str | None = None,
        tracking_number: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[Shipment], int]:
        """List paginated shipments with optional admin filters."""
        conditions: list[Any] = []
        if order_id is not None:
            conditions.append(Shipment.order_id == order_id)
        if status is not None:
            conditions.append(Shipment.status == status)
        if carrier_code is not None:
            conditions.append(Shipment.carrier_code == carrier_code.strip().lower())
        if tracking_number is not None:
            conditions.append(Shipment.tracking_number == tracking_number.strip())

        total_stmt = select(func.count()).select_from(Shipment).where(*conditions)
        total = int((await self._session.execute(total_stmt)).scalar_one())

        stmt = (
            select(Shipment)
            .options(
                selectinload(Shipment.items),
                selectinload(Shipment.tracking_events),
            )
            .where(*conditions)
            .order_by(Shipment.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        items = list((await self._session.execute(stmt)).scalars().unique().all())
        return items, total

    async def get_allocated_quantities_for_order(
        self,
        order_id: uuid.UUID,
    ) -> dict[uuid.UUID, int]:
        """Sum allocated quantities per order_item_id across non-cancelled shipments."""
        stmt = (
            select(ShipmentItem.order_item_id, func.coalesce(func.sum(ShipmentItem.quantity), 0))
            .join(Shipment, ShipmentItem.shipment_id == Shipment.id)
            .where(
                Shipment.order_id == order_id,
                Shipment.status != ShipmentStatus.CANCELLED,
            )
            .group_by(ShipmentItem.order_item_id)
        )
        rows = (await self._session.execute(stmt)).all()
        return {order_item_id: int(qty) for order_item_id, qty in rows}

    async def get_summary(self) -> dict[str, Any]:
        """Return shipment counts grouped by status."""
        stmt = select(Shipment.status, func.count(Shipment.id)).group_by(Shipment.status)
        rows = (await self._session.execute(stmt)).all()
        by_status: list[dict[str, Any]] = []
        total_shipments = 0
        for st, cnt in rows:
            count_int = int(cnt)
            total_shipments += count_int
            by_status.append({"status": str(st), "count": count_int})
        return {"total_shipments": total_shipments, "by_status": by_status}

    async def list_stale_active_shipments(
        self,
        cutoff: datetime,
        *,
        limit: int = 100,
    ) -> list[Shipment]:
        """Find active in-transit shipments not updated since cutoff."""
        stmt = (
            select(Shipment)
            .where(
                Shipment.status.in_(
                    [
                        ShipmentStatus.DISPATCHED,
                        ShipmentStatus.IN_TRANSIT,
                        ShipmentStatus.OUT_FOR_DELIVERY,
                    ]
                ),
                Shipment.updated_at < cutoff,
            )
            .order_by(Shipment.updated_at.asc())
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def has_tracking_event_by_provider_id(
        self,
        shipment_id: uuid.UUID,
        provider_event_id: str,
    ) -> bool:
        """Check whether a provider_event_id has already been recorded for a shipment."""
        stmt = (
            select(func.count())
            .select_from(ShipmentTrackingEvent)
            .where(
                ShipmentTrackingEvent.shipment_id == shipment_id,
                ShipmentTrackingEvent.provider_event_id == provider_event_id,
            )
        )
        return int((await self._session.execute(stmt)).scalar_one()) > 0

    async def add_shipment(self, shipment: Shipment) -> Shipment:
        """Persist a new Shipment and its items/events."""
        self._session.add(shipment)
        await self._session.flush()
        return shipment

    async def add_tracking_event(
        self,
        event: ShipmentTrackingEvent,
    ) -> ShipmentTrackingEvent:
        """Append an immutable ShipmentTrackingEvent."""
        self._session.add(event)
        await self._session.flush()
        return event

    async def save(self, shipment: Shipment) -> Shipment:
        """Flush and refresh an existing Shipment."""
        self._session.add(shipment)
        await self._session.flush()
        await self._session.refresh(shipment)
        return shipment

    async def get_webhook_event(
        self,
        provider: str,
        provider_event_id: str,
        *,
        for_update: bool = False,
    ) -> ShippingWebhookEvent | None:
        """Fetch an inbound shipping webhook event by (provider, provider_event_id)."""
        stmt = select(ShippingWebhookEvent).where(
            ShippingWebhookEvent.provider == provider,
            ShippingWebhookEvent.provider_event_id == provider_event_id,
        )
        if for_update:
            stmt = stmt.with_for_update()
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def add_webhook_event(self, event: ShippingWebhookEvent) -> ShippingWebhookEvent:
        """Persist a new ShippingWebhookEvent."""
        self._session.add(event)
        await self._session.flush()
        return event

    async def save_webhook_event(self, event: ShippingWebhookEvent) -> ShippingWebhookEvent:
        """Flush and refresh a ShippingWebhookEvent."""
        self._session.add(event)
        await self._session.flush()
        await self._session.refresh(event)
        return event
