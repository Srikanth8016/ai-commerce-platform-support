"""Business logic service for atomic inventory operations, reservations, and reporting."""

import math
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.modules.inventory.models import (
    Inventory,
    InventoryTransactionType,
    ReservationStatus,
)
from app.modules.inventory.notifications import (
    LoggingLowStockNotifier,
    LowStockNotifierPort,
)
from app.modules.inventory.repository import InventoryRepository
from app.modules.inventory.schemas import (
    InventoryCreate,
    InventoryListResponse,
    InventoryResponse,
    InventorySummaryResponse,
    InventoryTransactionListResponse,
    InventoryTransactionResponse,
    InventoryUpdate,
    LowStockResponse,
    ReservationListResponse,
    StockAdjustmentRequest,
    StockConfirmationRequest,
    StockReceiveRequest,
    StockReleaseRequest,
    StockReservationRequest,
    StockReservationResponse,
    StockReturnRequest,
)
from app.modules.products.models import Product, ProductVariant


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def _to_inventory_response(item: Inventory) -> InventoryResponse:
    return InventoryResponse(
        id=item.id,
        product_id=item.product_id,
        variant_id=item.variant_id,
        warehouse_code=item.warehouse_code,
        on_hand_quantity=item.on_hand_quantity,
        reserved_quantity=item.reserved_quantity,
        available_quantity=item.available_quantity,
        reorder_level=item.reorder_level,
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


class InventoryService:
    """Orchestrates atomic inventory mutations, row locking, and reporting."""

    def __init__(
        self,
        session: AsyncSession,
        notifier: LowStockNotifierPort | None = None,
    ) -> None:
        self._session = session
        self._repo = InventoryRepository(session)
        self._notifier: LowStockNotifierPort = notifier or LoggingLowStockNotifier()

    async def create_inventory(
        self,
        payload: InventoryCreate,
        *,
        actor_id: uuid.UUID | None = None,
    ) -> InventoryResponse:
        """Create a warehouse inventory record for an existing product/variant."""
        await self._verify_product_and_variant(
            product_id=payload.product_id,
            variant_id=payload.variant_id,
        )

        existing = await self._repo.find_existing(
            product_id=payload.product_id,
            variant_id=payload.variant_id,
            warehouse_code=payload.warehouse_code,
        )
        if existing is not None:
            raise ConflictError(
                "Inventory record already exists for this product/variant and warehouse."
            )

        try:
            record = await self._repo.create(
                product_id=payload.product_id,
                variant_id=payload.variant_id,
                warehouse_code=payload.warehouse_code,
                on_hand_quantity=payload.on_hand_quantity,
                reorder_level=payload.reorder_level,
            )
            if payload.on_hand_quantity > 0:
                await self._repo.add_transaction(
                    inventory_id=record.id,
                    transaction_type=InventoryTransactionType.STOCK_RECEIVED,
                    quantity=payload.on_hand_quantity,
                    reference_type="initial_stock",
                    reference_id=str(record.id),
                    idempotency_key=None,
                    reason="Initial inventory creation",
                    notes=None,
                    performed_by=actor_id,
                )
        except IntegrityError as exc:
            raise ConflictError("Duplicate or invalid inventory record.") from exc

        return _to_inventory_response(record)

    async def update_inventory(
        self,
        inventory_id: uuid.UUID,
        payload: InventoryUpdate,
    ) -> InventoryResponse:
        """Update non-ledger inventory configuration such as reorder_level."""
        record = await self._repo.get_by_id(inventory_id)
        if record is None:
            raise NotFoundError("Inventory record not found.")

        if payload.reorder_level is not None:
            record.reorder_level = payload.reorder_level
            record = await self._repo.save(record)

        return _to_inventory_response(record)

    async def get_inventory(self, inventory_id: uuid.UUID) -> InventoryResponse:
        """Fetch a single inventory record by ID."""
        record = await self._repo.get_by_id(inventory_id)
        if record is None:
            raise NotFoundError("Inventory record not found.")
        return _to_inventory_response(record)

    async def get_product_inventory(
        self,
        product_id: uuid.UUID,
        *,
        variant_id: uuid.UUID | None = None,
        warehouse_code: str | None = None,
    ) -> list[InventoryResponse]:
        """Get all warehouse stock records for a product."""
        records = await self._repo.get_by_product(
            product_id,
            variant_id=variant_id,
            warehouse_code=warehouse_code,
        )
        return [_to_inventory_response(r) for r in records]

    async def list_inventory(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        product_id: uuid.UUID | None = None,
        variant_id: uuid.UUID | None = None,
        warehouse_code: str | None = None,
    ) -> InventoryListResponse:
        """List paginated inventory records."""
        items, total = await self._repo.list_inventory(
            page=page,
            page_size=page_size,
            product_id=product_id,
            variant_id=variant_id,
            warehouse_code=warehouse_code,
        )
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return InventoryListResponse(
            items=[_to_inventory_response(i) for i in items],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    async def receive_stock(
        self,
        inventory_id: uuid.UUID,
        payload: StockReceiveRequest,
        *,
        actor_id: uuid.UUID | None = None,
    ) -> InventoryResponse:
        """Atomically receive stock and record a stock_received transaction."""
        await self._check_idempotency(payload.idempotency_key)

        record = await self._repo.get_for_update(inventory_id)
        if record is None:
            raise NotFoundError("Inventory record not found.")

        record.on_hand_quantity += payload.quantity
        try:
            saved = await self._repo.save(record)
            await self._repo.add_transaction(
                inventory_id=saved.id,
                transaction_type=InventoryTransactionType.STOCK_RECEIVED,
                quantity=payload.quantity,
                reference_type=payload.reference_type,
                reference_id=payload.reference_id,
                idempotency_key=payload.idempotency_key,
                reason=payload.reason,
                notes=payload.notes,
                performed_by=actor_id,
            )
        except IntegrityError as exc:
            raise ConflictError("Duplicate or invalid stock receipt operation.") from exc

        return _to_inventory_response(saved)

    async def adjust_stock(
        self,
        inventory_id: uuid.UUID,
        payload: StockAdjustmentRequest,
        *,
        actor_id: uuid.UUID | None = None,
    ) -> InventoryResponse:
        """Atomically apply an authorized positive or negative stock adjustment."""
        await self._check_idempotency(payload.idempotency_key)

        record = await self._repo.get_for_update(inventory_id)
        if record is None:
            raise NotFoundError("Inventory record not found.")

        new_on_hand = record.on_hand_quantity + payload.adjustment
        if new_on_hand < 0:
            raise BadRequestError("Stock adjustment cannot result in negative on-hand quantity.")
        if new_on_hand < record.reserved_quantity:
            raise BadRequestError(
                "Stock adjustment cannot reduce on-hand quantity below reserved quantity."
            )

        record.on_hand_quantity = new_on_hand
        direction_note = f"adjustment={payload.adjustment:+d}"
        combined_notes = f"{direction_note}; {payload.notes}" if payload.notes else direction_note

        try:
            saved = await self._repo.save(record)
            await self._repo.add_transaction(
                inventory_id=saved.id,
                transaction_type=InventoryTransactionType.STOCK_ADJUSTMENT,
                quantity=abs(payload.adjustment),
                reference_type=payload.reference_type,
                reference_id=payload.reference_id,
                idempotency_key=payload.idempotency_key,
                reason=payload.reason,
                notes=combined_notes,
                performed_by=actor_id,
            )
        except IntegrityError as exc:
            raise ConflictError("Duplicate or invalid stock adjustment operation.") from exc

        if saved.available_quantity <= saved.reorder_level:
            await self._notifier.notify_low_stock(saved)

        return _to_inventory_response(saved)

    async def reserve_stock(
        self,
        inventory_id: uuid.UUID,
        payload: StockReservationRequest,
        *,
        actor_id: uuid.UUID | None = None,
    ) -> StockReservationResponse:
        """Atomically reserve available stock using SELECT FOR UPDATE."""
        record = await self._repo.get_for_update(inventory_id)
        if record is None:
            raise NotFoundError("Inventory record not found.")

        existing_res = await self._repo.get_active_reservation_by_ref(
            inventory_id=inventory_id,
            reservation_reference=payload.reservation_reference,
        )
        if existing_res is not None:
            raise ConflictError(
                "An active reservation already exists for this reservation reference."
            )

        available = record.on_hand_quantity - record.reserved_quantity
        if payload.quantity > available:
            raise ConflictError(
                "Insufficient available stock "
                f"(requested={payload.quantity}, available={available})."
            )

        record.reserved_quantity += payload.quantity
        expires_at = datetime.now(UTC) + timedelta(minutes=payload.ttl_minutes)

        try:
            saved = await self._repo.save(record)
            reservation = await self._repo.add_reservation(
                inventory_id=saved.id,
                order_id=payload.order_id,
                reservation_reference=payload.reservation_reference,
                quantity=payload.quantity,
                expires_at=expires_at,
            )
            await self._repo.add_transaction(
                inventory_id=saved.id,
                transaction_type=InventoryTransactionType.STOCK_RESERVED,
                quantity=payload.quantity,
                reference_type="reservation",
                reference_id=str(reservation.id),
                idempotency_key=None,
                reason=f"Reserved for {payload.reservation_reference}",
                notes=payload.notes,
                performed_by=actor_id,
            )
        except IntegrityError as exc:
            raise ConflictError("Duplicate active reservation or constraint violation.") from exc

        if saved.available_quantity <= saved.reorder_level:
            await self._notifier.notify_low_stock(saved)

        return StockReservationResponse.model_validate(reservation)

    async def release_reservation(
        self,
        reservation_id: uuid.UUID,
        payload: StockReleaseRequest,
        *,
        actor_id: uuid.UUID | None = None,
    ) -> StockReservationResponse:
        """Release an active reservation without changing on_hand_quantity."""
        reservation = await self._repo.get_reservation_for_update(reservation_id)
        if reservation is None:
            raise NotFoundError("Inventory reservation not found.")
        if reservation.status != ReservationStatus.ACTIVE:
            raise ConflictError(
                f"Reservation cannot be released from status '{reservation.status}'."
            )

        record = await self._repo.get_for_update(reservation.inventory_id)
        if record is None:
            raise NotFoundError("Inventory record not found.")

        if record.reserved_quantity < reservation.quantity:
            raise ConflictError("Reserved quantity invariant violation detected.")

        record.reserved_quantity -= reservation.quantity
        reservation.status = (
            ReservationStatus.CANCELLED if payload.mark_cancelled else ReservationStatus.RELEASED
        )

        await self._repo.save(record)
        await self._session.flush()
        await self._session.refresh(reservation)
        await self._repo.add_transaction(
            inventory_id=record.id,
            transaction_type=InventoryTransactionType.STOCK_RELEASED,
            quantity=reservation.quantity,
            reference_type="reservation",
            reference_id=str(reservation.id),
            idempotency_key=None,
            reason=payload.reason,
            notes=payload.notes,
            performed_by=actor_id,
        )
        return StockReservationResponse.model_validate(reservation)

    async def confirm_reservation(
        self,
        reservation_id: uuid.UUID,
        payload: StockConfirmationRequest,
        *,
        actor_id: uuid.UUID | None = None,
    ) -> StockReservationResponse:
        """Confirm an active reservation and deduct physical on_hand_quantity."""
        reservation = await self._repo.get_reservation_for_update(reservation_id)
        if reservation is None:
            raise NotFoundError("Inventory reservation not found.")
        if reservation.status != ReservationStatus.ACTIVE:
            raise ConflictError(
                f"Reservation cannot be confirmed from status '{reservation.status}'."
            )
        if _ensure_utc(reservation.expires_at) <= datetime.now(UTC):
            raise ConflictError("Reservation has expired and cannot be confirmed.")

        record = await self._repo.get_for_update(reservation.inventory_id)
        if record is None:
            raise NotFoundError("Inventory record not found.")

        if (
            record.reserved_quantity < reservation.quantity
            or record.on_hand_quantity < reservation.quantity
        ):
            raise ConflictError("Insufficient stock state to confirm reservation.")

        record.reserved_quantity -= reservation.quantity
        record.on_hand_quantity -= reservation.quantity
        reservation.status = ReservationStatus.CONFIRMED
        if payload.order_id is not None:
            reservation.order_id = payload.order_id

        saved = await self._repo.save(record)
        await self._session.flush()
        await self._session.refresh(reservation)
        await self._repo.add_transaction(
            inventory_id=saved.id,
            transaction_type=InventoryTransactionType.STOCK_DEDUCTED,
            quantity=reservation.quantity,
            reference_type="reservation",
            reference_id=str(reservation.id),
            idempotency_key=None,
            reason=payload.reason,
            notes=payload.notes,
            performed_by=actor_id,
        )

        if saved.available_quantity <= saved.reorder_level:
            await self._notifier.notify_low_stock(saved)

        return StockReservationResponse.model_validate(reservation)

    async def return_stock(
        self,
        inventory_id: uuid.UUID,
        payload: StockReturnRequest,
        *,
        actor_id: uuid.UUID | None = None,
    ) -> InventoryResponse:
        """Process returned stock; restock only if is_restockable is True."""
        await self._check_idempotency(payload.idempotency_key)

        record = await self._repo.get_for_update(inventory_id)
        if record is None:
            raise NotFoundError("Inventory record not found.")

        tx_type = (
            InventoryTransactionType.STOCK_RETURNED
            if payload.is_restockable
            else InventoryTransactionType.STOCK_DAMAGED
        )
        if payload.is_restockable:
            record.on_hand_quantity += payload.quantity

        try:
            saved = await self._repo.save(record)
            await self._repo.add_transaction(
                inventory_id=saved.id,
                transaction_type=tx_type,
                quantity=payload.quantity,
                reference_type=payload.reference_type,
                reference_id=payload.reference_id,
                idempotency_key=payload.idempotency_key,
                reason=payload.reason,
                notes=payload.notes,
                performed_by=actor_id,
            )
        except IntegrityError as exc:
            raise ConflictError("Duplicate or invalid stock return operation.") from exc

        return _to_inventory_response(saved)

    async def expire_reservations(self, *, batch_size: int = 100) -> int:
        """Expire a bounded batch of stale active reservations idempotently."""
        now = datetime.now(UTC)
        expired_batch = await self._repo.fetch_expired_active_reservations_for_update(
            now=now,
            batch_size=batch_size,
        )
        if not expired_batch:
            return 0

        inv_map = await self._repo.get_many_for_update(
            [res.inventory_id for res in expired_batch]
        )

        processed = 0
        for res in expired_batch:
            record = inv_map.get(res.inventory_id)
            if record is None or record.reserved_quantity < res.quantity:
                continue
            record.reserved_quantity -= res.quantity
            res.status = ReservationStatus.EXPIRED
            await self._repo.add_transaction(
                inventory_id=record.id,
                transaction_type=InventoryTransactionType.STOCK_RELEASED,
                quantity=res.quantity,
                reference_type="reservation_expiration",
                reference_id=str(res.id),
                idempotency_key=None,
                reason="Reservation expired",
                notes=f"Expired at {res.expires_at.isoformat()}",
                performed_by=None,
            )
            processed += 1

        await self._session.flush()
        return processed

    async def list_low_stock(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        warehouse_code: str | None = None,
    ) -> LowStockResponse:
        """Return paginated low-stock items (available_quantity <= reorder_level)."""
        items, total = await self._repo.list_low_stock(
            page=page,
            page_size=page_size,
            warehouse_code=warehouse_code,
        )
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return LowStockResponse(
            items=[_to_inventory_response(i) for i in items],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            alert_type="low_stock",
        )

    async def list_out_of_stock(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        warehouse_code: str | None = None,
    ) -> LowStockResponse:
        """Return paginated out-of-stock items (available_quantity <= 0)."""
        items, total = await self._repo.list_out_of_stock(
            page=page,
            page_size=page_size,
            warehouse_code=warehouse_code,
        )
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return LowStockResponse(
            items=[_to_inventory_response(i) for i in items],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            alert_type="out_of_stock",
        )

    async def get_summary(
        self,
        *,
        warehouse_code: str | None = None,
    ) -> InventorySummaryResponse:
        """Return aggregated inventory summary metrics."""
        total_records, sum_on_hand, sum_reserved, low_cnt, oos_cnt = (
            await self._repo.get_summary(warehouse_code=warehouse_code)
        )
        return InventorySummaryResponse(
            total_records=total_records,
            total_on_hand=sum_on_hand,
            total_reserved=sum_reserved,
            total_available=sum_on_hand - sum_reserved,
            low_stock_count=low_cnt,
            out_of_stock_count=oos_cnt,
        )

    async def list_transactions(
        self,
        inventory_id: uuid.UUID,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> InventoryTransactionListResponse:
        """Return paginated immutable transaction history for an inventory item."""
        if await self._repo.get_by_id(inventory_id) is None:
            raise NotFoundError("Inventory record not found.")

        items, total = await self._repo.list_transactions(
            inventory_id=inventory_id,
            page=page,
            page_size=page_size,
        )
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return InventoryTransactionListResponse(
            items=[InventoryTransactionResponse.model_validate(i) for i in items],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    async def list_reservations(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        inventory_id: uuid.UUID | None = None,
        status: str | None = None,
    ) -> ReservationListResponse:
        """Return paginated inventory reservations."""
        items, total = await self._repo.list_reservations(
            page=page,
            page_size=page_size,
            inventory_id=inventory_id,
            status=status,
        )
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return ReservationListResponse(
            items=[StockReservationResponse.model_validate(i) for i in items],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    async def _check_idempotency(self, idempotency_key: str | None) -> None:
        if not idempotency_key:
            return
        existing = await self._repo.get_transaction_by_idempotency_key(idempotency_key)
        if existing is not None:
            raise ConflictError(
                f"Duplicate operation rejected for idempotency_key '{idempotency_key}'."
            )

    async def _verify_product_and_variant(
        self,
        *,
        product_id: uuid.UUID,
        variant_id: uuid.UUID | None,
    ) -> None:
        prod_row = (
            await self._session.execute(select(Product.id).where(Product.id == product_id))
        ).scalar_one_or_none()
        if prod_row is None:
            raise NotFoundError("Product not found.")

        if variant_id is not None:
            var_prod_id = (
                await self._session.execute(
                    select(ProductVariant.product_id).where(ProductVariant.id == variant_id)
                )
            ).scalar_one_or_none()
            if var_prod_id is None:
                raise NotFoundError("Product variant not found.")
            if var_prod_id != product_id:
                raise BadRequestError("Variant does not belong to the specified product.")
