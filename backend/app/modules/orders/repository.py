"""Async repository for orders, order items, status history, and linked reservations."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.inventory.models import InventoryReservation, ReservationStatus
from app.modules.orders.models import Order, OrderStatus, OrderStatusHistory


class OrderRepository:
    """Data access layer for orders and order audit history."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(
        self,
        order_id: uuid.UUID,
        *,
        for_update: bool = False,
    ) -> Order | None:
        """Fetch an order by ID with items and status history."""
        stmt = (
            select(Order)
            .options(selectinload(Order.items), selectinload(Order.status_history))
            .where(Order.id == order_id)
        )
        if for_update:
            stmt = stmt.with_for_update()
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_id_for_user(
        self,
        order_id: uuid.UUID,
        user_id: uuid.UUID,
        *,
        for_update: bool = False,
    ) -> Order | None:
        """Fetch an order owned by a specific user."""
        stmt = (
            select(Order)
            .options(selectinload(Order.items), selectinload(Order.status_history))
            .where(Order.id == order_id, Order.user_id == user_id)
        )
        if for_update:
            stmt = stmt.with_for_update()
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_order_number_for_user(
        self,
        order_number: str,
        user_id: uuid.UUID,
    ) -> Order | None:
        """Fetch an order by order_number owned by a specific user."""
        stmt = (
            select(Order)
            .options(selectinload(Order.items), selectinload(Order.status_history))
            .where(Order.order_number == order_number, Order.user_id == user_id)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_idempotency_key(
        self,
        user_id: uuid.UUID,
        idempotency_key: str,
        *,
        for_update: bool = False,
    ) -> Order | None:
        """Fetch an existing order by (user_id, idempotency_key)."""
        stmt = (
            select(Order)
            .options(selectinload(Order.items), selectinload(Order.status_history))
            .where(
                Order.user_id == user_id,
                Order.idempotency_key == idempotency_key,
            )
        )
        if for_update:
            stmt = stmt.with_for_update()
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_for_user(
        self,
        user_id: uuid.UUID,
        *,
        status: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[Order], int]:
        """List paginated orders for a specific customer."""
        conditions = [Order.user_id == user_id]
        if status is not None:
            conditions.append(Order.status == status)

        total_stmt = select(func.count()).select_from(Order).where(*conditions)
        total = int((await self._session.execute(total_stmt)).scalar_one())

        stmt = (
            select(Order)
            .options(selectinload(Order.items), selectinload(Order.status_history))
            .where(*conditions)
            .order_by(Order.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        orders = list((await self._session.execute(stmt)).scalars().unique().all())
        return orders, total

    async def list_admin(
        self,
        *,
        status: str | None = None,
        payment_status: str | None = None,
        fulfillment_status: str | None = None,
        user_id: uuid.UUID | None = None,
        order_number: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[Order], int]:
        """List paginated orders with optional admin filters."""
        conditions: list[Any] = []
        if status is not None:
            conditions.append(Order.status == status)
        if payment_status is not None:
            conditions.append(Order.payment_status == payment_status)
        if fulfillment_status is not None:
            conditions.append(Order.fulfillment_status == fulfillment_status)
        if user_id is not None:
            conditions.append(Order.user_id == user_id)
        if order_number is not None:
            conditions.append(Order.order_number == order_number)

        total_stmt = select(func.count()).select_from(Order).where(*conditions)
        total = int((await self._session.execute(total_stmt)).scalar_one())

        stmt = (
            select(Order)
            .options(selectinload(Order.items), selectinload(Order.status_history))
            .where(*conditions)
            .order_by(Order.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        orders = list((await self._session.execute(stmt)).scalars().unique().all())
        return orders, total

    async def get_admin_summary(self) -> dict[str, Any]:
        """Compute aggregate order counts and gross totals by status."""
        grouped_stmt = select(
            Order.status,
            func.count(Order.id),
            func.coalesce(func.sum(Order.total_amount), Decimal("0.00")),
        ).group_by(Order.status)
        rows = (await self._session.execute(grouped_stmt)).all()

        refund_stmt = (
            select(func.count())
            .select_from(Order)
            .where(Order.refund_required.is_(True))
        )
        refund_required_orders = int((await self._session.execute(refund_stmt)).scalar_one())

        total_orders = 0
        total_revenue = Decimal("0.00")
        pending_orders = 0
        cancelled_orders = 0
        by_status: list[dict[str, Any]] = []

        for row_status, row_count, row_sum in rows:
            count_int = int(row_count)
            amount_dec = Decimal(row_sum)
            total_orders += count_int
            if row_status != OrderStatus.CANCELLED:
                total_revenue += amount_dec
            if row_status == OrderStatus.PENDING:
                pending_orders = count_int
            elif row_status == OrderStatus.CANCELLED:
                cancelled_orders = count_int
            by_status.append(
                {
                    "status": str(row_status),
                    "count": count_int,
                    "total_amount": amount_dec,
                }
            )

        return {
            "total_orders": total_orders,
            "total_revenue": total_revenue,
            "pending_orders": pending_orders,
            "cancelled_orders": cancelled_orders,
            "refund_required_orders": refund_required_orders,
            "by_status": by_status,
        }

    async def list_stale_pending_orders(
        self,
        cutoff: datetime,
        *,
        limit: int = 100,
    ) -> list[Order]:
        """Find pending orders created before cutoff for automated expiration."""
        stmt = (
            select(Order)
            .where(
                Order.status == OrderStatus.PENDING,
                Order.created_at < cutoff,
            )
            .order_by(Order.created_at.asc())
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def get_active_reservations_for_order(
        self,
        order_id: uuid.UUID,
        *,
        for_update: bool = True,
    ) -> list[InventoryReservation]:
        """Return active inventory reservations linked to an order."""
        stmt = select(InventoryReservation).where(
            InventoryReservation.order_id == order_id,
            InventoryReservation.status == ReservationStatus.ACTIVE,
        )
        if for_update:
            stmt = stmt.with_for_update()
        return list((await self._session.execute(stmt)).scalars().all())

    async def add_order(self, order: Order) -> Order:
        """Persist a new Order with its child items and initial history."""
        self._session.add(order)
        await self._session.flush()
        return order

    async def add_status_history(self, entry: OrderStatusHistory) -> OrderStatusHistory:
        """Append an immutable OrderStatusHistory record."""
        self._session.add(entry)
        await self._session.flush()
        return entry

    async def save(self, order: Order) -> Order:
        """Flush and refresh an existing Order."""
        self._session.add(order)
        await self._session.flush()
        await self._session.refresh(order)
        return order
