"""Unit tests for Inventory schemas, business rules, expiration, and Celery task."""

import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from pydantic import ValidationError

from app.core.exceptions import BadRequestError, ConflictError
from app.infrastructure.celery_app import celery_app
from app.modules.inventory.models import (
    InventoryTransactionType,
    ReservationStatus,
)
from app.modules.inventory.schemas import (
    StockAdjustmentRequest,
    StockConfirmationRequest,
    StockReleaseRequest,
    StockReservationRequest,
    StockReturnRequest,
)
from app.modules.inventory.services import InventoryService
from app.workers.inventory_tasks import expire_stale_reservations


def _fake_inventory(
    *,
    on_hand: int = 100,
    reserved: int = 20,
    reorder_level: int = 10,
) -> SimpleNamespace:
    now = datetime.now(UTC)
    return SimpleNamespace(
        id=uuid.uuid4(),
        product_id=uuid.uuid4(),
        variant_id=None,
        warehouse_code="DEFAULT",
        on_hand_quantity=on_hand,
        reserved_quantity=reserved,
        available_quantity=on_hand - reserved,
        reorder_level=reorder_level,
        created_at=now,
        updated_at=now,
    )


def test_inventory_schema_validation() -> None:
    """Verify non-zero adjustment and positive quantity constraints."""
    with pytest.raises(ValidationError, match="non-zero"):
        StockAdjustmentRequest(adjustment=0, reason="Invalid zero")

    with pytest.raises(ValidationError):
        StockReservationRequest(quantity=0, reservation_reference="ref-1")


@pytest.mark.asyncio
async def test_adjust_stock_rejects_negative_and_below_reserved() -> None:
    """Verify adjustments cannot make on_hand < 0 or on_hand < reserved."""
    session = AsyncMock()
    service = InventoryService(session)
    item = _fake_inventory(on_hand=25, reserved=20)

    service._repo = MagicMock()
    service._repo.get_transaction_by_idempotency_key = AsyncMock(return_value=None)
    service._repo.get_for_update = AsyncMock(return_value=item)

    with pytest.raises(BadRequestError, match="negative"):
        await service.adjust_stock(
            item.id,
            StockAdjustmentRequest(adjustment=-30, reason="Damaged writeoff"),
        )

    with pytest.raises(BadRequestError, match="below reserved"):
        await service.adjust_stock(
            item.id,
            StockAdjustmentRequest(adjustment=-10, reason="Cycle count"),
        )


@pytest.mark.asyncio
async def test_reserve_release_confirm_and_duplicate_confirm_guard() -> None:
    """Verify reservation insufficient stock, release, confirm, and duplicate guard."""
    session = AsyncMock()
    notifier = MagicMock()
    notifier.notify_low_stock = AsyncMock()
    service = InventoryService(session, notifier=notifier)

    item = _fake_inventory(on_hand=10, reserved=8, reorder_level=5)
    service._repo = MagicMock()
    service._repo.get_for_update = AsyncMock(return_value=item)
    service._repo.get_active_reservation_by_ref = AsyncMock(return_value=None)

    with pytest.raises(ConflictError, match="Insufficient available stock"):
        await service.reserve_stock(
            item.id,
            StockReservationRequest(quantity=5, reservation_reference="chk-1"),
        )

    res = SimpleNamespace(
        id=uuid.uuid4(),
        inventory_id=item.id,
        order_id=None,
        reservation_reference="chk-2",
        quantity=2,
        status=ReservationStatus.ACTIVE,
        expires_at=datetime.now(UTC) + timedelta(minutes=15),
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    service._repo.get_reservation_for_update = AsyncMock(return_value=res)
    service._repo.save = AsyncMock(return_value=item)
    service._repo.add_transaction = AsyncMock()

    confirmed = await service.confirm_reservation(res.id, StockConfirmationRequest())
    assert confirmed.status == ReservationStatus.CONFIRMED
    assert item.on_hand_quantity == 8
    assert item.reserved_quantity == 6

    with pytest.raises(ConflictError, match="cannot be confirmed"):
        await service.confirm_reservation(res.id, StockConfirmationRequest())


@pytest.mark.asyncio
async def test_release_reservation_keeps_on_hand_unchanged() -> None:
    """Verify releasing a reservation lowers reserved_quantity without touching on_hand."""
    session = AsyncMock()
    service = InventoryService(session)
    item = _fake_inventory(on_hand=50, reserved=10)
    res = SimpleNamespace(
        id=uuid.uuid4(),
        inventory_id=item.id,
        order_id=None,
        reservation_reference="chk-rel",
        quantity=4,
        status=ReservationStatus.ACTIVE,
        expires_at=datetime.now(UTC) + timedelta(minutes=15),
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )

    service._repo = MagicMock()
    service._repo.get_reservation_for_update = AsyncMock(return_value=res)
    service._repo.get_for_update = AsyncMock(return_value=item)
    service._repo.save = AsyncMock(return_value=item)
    service._repo.add_transaction = AsyncMock()

    released = await service.release_reservation(res.id, StockReleaseRequest())
    assert released.status == ReservationStatus.RELEASED
    assert item.on_hand_quantity == 50
    assert item.reserved_quantity == 6


@pytest.mark.asyncio
async def test_return_sellable_vs_damaged_stock() -> None:
    """Verify sellable returns restock while damaged returns do not."""
    session = AsyncMock()
    service = InventoryService(session)
    item = _fake_inventory(on_hand=20, reserved=0)

    service._repo = MagicMock()
    service._repo.get_transaction_by_idempotency_key = AsyncMock(return_value=None)
    service._repo.get_for_update = AsyncMock(return_value=item)
    service._repo.save = AsyncMock(side_effect=lambda rec: rec)
    service._repo.add_transaction = AsyncMock()

    await service.return_stock(
        item.id,
        StockReturnRequest(quantity=3, is_restockable=True, reason="Unopened return"),
    )
    assert item.on_hand_quantity == 23
    assert (
        service._repo.add_transaction.call_args.kwargs["transaction_type"]
        == InventoryTransactionType.STOCK_RETURNED
    )

    await service.return_stock(
        item.id,
        StockReturnRequest(quantity=2, is_restockable=False, reason="Broken screen"),
    )
    assert item.on_hand_quantity == 23
    assert (
        service._repo.add_transaction.call_args.kwargs["transaction_type"]
        == InventoryTransactionType.STOCK_DAMAGED
    )


@pytest.mark.asyncio
async def test_expire_reservations_is_idempotent() -> None:
    """Verify expiration releases stock once and returns 0 when re-run."""
    session = AsyncMock()
    service = InventoryService(session)
    item = _fake_inventory(on_hand=10, reserved=3)
    expired_res = SimpleNamespace(
        id=uuid.uuid4(),
        inventory_id=item.id,
        quantity=3,
        status=ReservationStatus.ACTIVE,
        expires_at=datetime.now(UTC) - timedelta(minutes=5),
    )

    service._repo = MagicMock()
    service._repo.fetch_expired_active_reservations_for_update = AsyncMock(
        side_effect=[[expired_res], []]
    )
    service._repo.get_many_for_update = AsyncMock(return_value={item.id: item})
    service._repo.add_transaction = AsyncMock()

    first_count = await service.expire_reservations(batch_size=50)
    second_count = await service.expire_reservations(batch_size=50)

    assert first_count == 1
    assert second_count == 0
    assert item.reserved_quantity == 0
    assert expired_res.status == ReservationStatus.EXPIRED


def test_celery_expiration_task_registered() -> None:
    """Verify expire_stale_reservations task is registered on celery_app."""
    assert expire_stale_reservations.name == (
        "app.workers.inventory_tasks.expire_stale_reservations"
    )
    assert "app.workers.inventory_tasks" in celery_app.conf.include
