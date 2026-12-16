"""Async SQLAlchemy repository for inventory, transactions, and reservations."""

import uuid
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.inventory.models import (
    Inventory,
    InventoryReservation,
    InventoryTransaction,
    ReservationStatus,
)


class InventoryRepository:
    """Database access and row-locking operations for Inventory entities."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, inventory_id: uuid.UUID) -> Inventory | None:
        """Fetch an inventory record by UUID."""
        stmt = select(Inventory).where(Inventory.id == inventory_id)
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_for_update(self, inventory_id: uuid.UUID) -> Inventory | None:
        """Fetch and lock an inventory row using PostgreSQL SELECT FOR UPDATE."""
        stmt = (
            select(Inventory)
            .where(Inventory.id == inventory_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_many_for_update(
        self,
        inventory_ids: list[uuid.UUID],
    ) -> dict[uuid.UUID, Inventory]:
        """Lock multiple inventory rows in deterministic UUID order to avoid deadlocks."""
        if not inventory_ids:
            return {}
        ordered_ids = sorted(set(inventory_ids))
        stmt = (
            select(Inventory)
            .where(Inventory.id.in_(ordered_ids))
            .order_by(Inventory.id.asc())
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        return {row.id: row for row in rows}

    async def find_existing(
        self,
        *,
        product_id: uuid.UUID,
        variant_id: uuid.UUID | None,
        warehouse_code: str,
    ) -> Inventory | None:
        """Check whether an inventory record already exists for SKU + warehouse."""
        stmt = select(Inventory).where(
            Inventory.product_id == product_id,
            Inventory.warehouse_code == warehouse_code,
            Inventory.variant_id.is_(None)
            if variant_id is None
            else Inventory.variant_id == variant_id,
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_by_product(
        self,
        product_id: uuid.UUID,
        *,
        variant_id: uuid.UUID | None = None,
        warehouse_code: str | None = None,
    ) -> list[Inventory]:
        """List inventory records for a product (optionally filtered by variant/warehouse)."""
        conditions = [Inventory.product_id == product_id]
        if variant_id is not None:
            conditions.append(Inventory.variant_id == variant_id)
        if warehouse_code is not None:
            conditions.append(Inventory.warehouse_code == warehouse_code.strip().upper())

        stmt = (
            select(Inventory)
            .where(*conditions)
            .order_by(Inventory.warehouse_code.asc(), Inventory.created_at.asc())
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def list_inventory(
        self,
        *,
        page: int,
        page_size: int,
        product_id: uuid.UUID | None = None,
        variant_id: uuid.UUID | None = None,
        warehouse_code: str | None = None,
    ) -> tuple[list[Inventory], int]:
        """List paginated inventory records with optional filters."""
        conditions = []
        if product_id is not None:
            conditions.append(Inventory.product_id == product_id)
        if variant_id is not None:
            conditions.append(Inventory.variant_id == variant_id)
        if warehouse_code is not None:
            conditions.append(Inventory.warehouse_code == warehouse_code.strip().upper())

        count_stmt = select(func.count()).select_from(Inventory).where(*conditions)
        total = int((await self._session.execute(count_stmt)).scalar_one())

        offset = (page - 1) * page_size
        list_stmt = (
            select(Inventory)
            .where(*conditions)
            .order_by(Inventory.updated_at.desc(), Inventory.id.asc())
            .offset(offset)
            .limit(page_size)
        )
        items = list((await self._session.execute(list_stmt)).scalars().all())
        return items, total

    async def list_low_stock(
        self,
        *,
        page: int,
        page_size: int,
        warehouse_code: str | None = None,
    ) -> tuple[list[Inventory], int]:
        """List inventory where available_quantity <= reorder_level."""
        conditions = [
            (Inventory.on_hand_quantity - Inventory.reserved_quantity) <= Inventory.reorder_level
        ]
        if warehouse_code is not None:
            conditions.append(Inventory.warehouse_code == warehouse_code.strip().upper())

        count_stmt = select(func.count()).select_from(Inventory).where(*conditions)
        total = int((await self._session.execute(count_stmt)).scalar_one())

        offset = (page - 1) * page_size
        list_stmt = (
            select(Inventory)
            .where(*conditions)
            .order_by(
                (Inventory.on_hand_quantity - Inventory.reserved_quantity).asc(),
                Inventory.id.asc(),
            )
            .offset(offset)
            .limit(page_size)
        )
        items = list((await self._session.execute(list_stmt)).scalars().all())
        return items, total

    async def list_out_of_stock(
        self,
        *,
        page: int,
        page_size: int,
        warehouse_code: str | None = None,
    ) -> tuple[list[Inventory], int]:
        """List inventory where available_quantity <= 0."""
        conditions = [(Inventory.on_hand_quantity - Inventory.reserved_quantity) <= 0]
        if warehouse_code is not None:
            conditions.append(Inventory.warehouse_code == warehouse_code.strip().upper())

        count_stmt = select(func.count()).select_from(Inventory).where(*conditions)
        total = int((await self._session.execute(count_stmt)).scalar_one())

        offset = (page - 1) * page_size
        list_stmt = (
            select(Inventory)
            .where(*conditions)
            .order_by(Inventory.warehouse_code.asc(), Inventory.id.asc())
            .offset(offset)
            .limit(page_size)
        )
        items = list((await self._session.execute(list_stmt)).scalars().all())
        return items, total

    async def get_summary(
        self,
        *,
        warehouse_code: str | None = None,
    ) -> tuple[int, int, int, int, int]:
        """Return (records, on_hand, reserved, low_stock_count, out_of_stock_count)."""
        conditions = []
        if warehouse_code is not None:
            conditions.append(Inventory.warehouse_code == warehouse_code.strip().upper())

        available_expr = Inventory.on_hand_quantity - Inventory.reserved_quantity
        stmt = select(
            func.count(Inventory.id),
            func.coalesce(func.sum(Inventory.on_hand_quantity), 0),
            func.coalesce(func.sum(Inventory.reserved_quantity), 0),
            func.count(Inventory.id).filter(available_expr <= Inventory.reorder_level),
            func.count(Inventory.id).filter(available_expr <= 0),
        ).where(*conditions)

        row = (await self._session.execute(stmt)).one()
        return int(row[0]), int(row[1]), int(row[2]), int(row[3]), int(row[4])

    async def create(
        self,
        *,
        product_id: uuid.UUID,
        variant_id: uuid.UUID | None,
        warehouse_code: str,
        on_hand_quantity: int,
        reorder_level: int,
    ) -> Inventory:
        """Persist a new inventory record."""
        record = Inventory(
            product_id=product_id,
            variant_id=variant_id,
            warehouse_code=warehouse_code,
            on_hand_quantity=on_hand_quantity,
            reserved_quantity=0,
            reorder_level=reorder_level,
        )
        self._session.add(record)
        await self._session.flush()
        await self._session.refresh(record)
        return record

    async def save(self, record: Inventory) -> Inventory:
        """Flush and refresh an updated inventory record."""
        await self._session.flush()
        await self._session.refresh(record)
        return record

    async def get_transaction_by_idempotency_key(
        self,
        idempotency_key: str,
    ) -> InventoryTransaction | None:
        """Look up an existing transaction by idempotency key."""
        stmt = select(InventoryTransaction).where(
            InventoryTransaction.idempotency_key == idempotency_key
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def add_transaction(
        self,
        *,
        inventory_id: uuid.UUID,
        transaction_type: str,
        quantity: int,
        reference_type: str | None,
        reference_id: str | None,
        idempotency_key: str | None,
        reason: str | None,
        notes: str | None,
        performed_by: uuid.UUID | None,
    ) -> InventoryTransaction:
        """Append an immutable transaction entry to the inventory ledger."""
        tx = InventoryTransaction(
            inventory_id=inventory_id,
            transaction_type=transaction_type,
            quantity=quantity,
            reference_type=reference_type,
            reference_id=reference_id,
            idempotency_key=idempotency_key,
            reason=reason,
            notes=notes,
            performed_by=performed_by,
        )
        self._session.add(tx)
        await self._session.flush()
        await self._session.refresh(tx)
        return tx

    async def list_transactions(
        self,
        *,
        inventory_id: uuid.UUID,
        page: int,
        page_size: int,
    ) -> tuple[list[InventoryTransaction], int]:
        """List immutable transaction history for an inventory record."""
        count_stmt = (
            select(func.count())
            .select_from(InventoryTransaction)
            .where(InventoryTransaction.inventory_id == inventory_id)
        )
        total = int((await self._session.execute(count_stmt)).scalar_one())

        offset = (page - 1) * page_size
        list_stmt = (
            select(InventoryTransaction)
            .where(InventoryTransaction.inventory_id == inventory_id)
            .order_by(InventoryTransaction.created_at.desc(), InventoryTransaction.id.desc())
            .offset(offset)
            .limit(page_size)
        )
        items = list((await self._session.execute(list_stmt)).scalars().all())
        return items, total

    async def get_reservation_for_update(
        self,
        reservation_id: uuid.UUID,
    ) -> InventoryReservation | None:
        """Fetch and lock a reservation row using SELECT FOR UPDATE."""
        stmt = (
            select(InventoryReservation)
            .where(InventoryReservation.id == reservation_id)
            .with_for_update()
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_active_reservation_by_ref(
        self,
        *,
        inventory_id: uuid.UUID,
        reservation_reference: str,
    ) -> InventoryReservation | None:
        """Check whether an active reservation already exists for reference + inventory."""
        stmt = select(InventoryReservation).where(
            InventoryReservation.inventory_id == inventory_id,
            InventoryReservation.reservation_reference == reservation_reference,
            InventoryReservation.status == ReservationStatus.ACTIVE,
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def add_reservation(
        self,
        *,
        inventory_id: uuid.UUID,
        order_id: uuid.UUID | None,
        reservation_reference: str,
        quantity: int,
        expires_at: datetime,
    ) -> InventoryReservation:
        """Create a new active inventory reservation."""
        reservation = InventoryReservation(
            inventory_id=inventory_id,
            order_id=order_id,
            reservation_reference=reservation_reference,
            quantity=quantity,
            status=ReservationStatus.ACTIVE,
            expires_at=expires_at,
        )
        self._session.add(reservation)
        await self._session.flush()
        await self._session.refresh(reservation)
        return reservation

    async def list_reservations(
        self,
        *,
        page: int,
        page_size: int,
        inventory_id: uuid.UUID | None = None,
        status: str | None = None,
    ) -> tuple[list[InventoryReservation], int]:
        """List paginated reservations with optional filters."""
        conditions = []
        if inventory_id is not None:
            conditions.append(InventoryReservation.inventory_id == inventory_id)
        if status is not None:
            conditions.append(InventoryReservation.status == status)

        count_stmt = select(func.count()).select_from(InventoryReservation).where(*conditions)
        total = int((await self._session.execute(count_stmt)).scalar_one())

        offset = (page - 1) * page_size
        list_stmt = (
            select(InventoryReservation)
            .where(*conditions)
            .order_by(InventoryReservation.created_at.desc(), InventoryReservation.id.desc())
            .offset(offset)
            .limit(page_size)
        )
        items = list((await self._session.execute(list_stmt)).scalars().all())
        return items, total

    async def fetch_expired_active_reservations_for_update(
        self,
        *,
        now: datetime,
        batch_size: int,
    ) -> list[InventoryReservation]:
        """Lock a bounded batch of expired active reservations (SKIP LOCKED)."""
        stmt = (
            select(InventoryReservation)
            .where(
                InventoryReservation.status == ReservationStatus.ACTIVE,
                InventoryReservation.expires_at <= now,
            )
            .order_by(InventoryReservation.expires_at.asc())
            .limit(batch_size)
            .with_for_update(skip_locked=True)
        )
        return list((await self._session.execute(stmt)).scalars().all())
