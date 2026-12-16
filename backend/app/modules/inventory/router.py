"""Versioned HTTP endpoints for inventory management, stock mutations, and reporting."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.modules.auth.dependencies import require_permissions
from app.modules.inventory.models import ReservationStatus
from app.modules.inventory.schemas import (
    InventoryCreate,
    InventoryListResponse,
    InventoryResponse,
    InventorySummaryResponse,
    InventoryTransactionListResponse,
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
from app.modules.inventory.services import InventoryService
from app.modules.users.constants import PermissionName
from app.modules.users.models import User

router = APIRouter(prefix="/inventory", tags=["inventory"])


def get_inventory_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> InventoryService:
    """Provide InventoryService bound to the current request session."""
    return InventoryService(session)


@router.post(
    "",
    response_model=InventoryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an inventory record",
    responses={
        401: {"description": "Unauthorized"},
        403: {"description": "Forbidden"},
        404: {"description": "Product or variant not found"},
        409: {"description": "Duplicate inventory record"},
    },
)
async def create_inventory(
    payload: InventoryCreate,
    actor: Annotated[User, Depends(require_permissions(PermissionName.INVENTORY_MANAGE))],
    service: Annotated[InventoryService, Depends(get_inventory_service)],
) -> InventoryResponse:
    """Create a warehouse stock record for a product or variant."""
    return await service.create_inventory(payload, actor_id=actor.id)


@router.get(
    "",
    response_model=InventoryListResponse,
    status_code=status.HTTP_200_OK,
    summary="List inventory records",
)
async def list_inventory(
    _: Annotated[User, Depends(require_permissions(PermissionName.INVENTORY_READ))],
    service: Annotated[InventoryService, Depends(get_inventory_service)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    product_id: uuid.UUID | None = None,
    variant_id: uuid.UUID | None = None,
    warehouse_code: Annotated[str | None, Query(max_length=64)] = None,
) -> InventoryListResponse:
    """List paginated inventory records with optional filters."""
    return await service.list_inventory(
        page=page,
        page_size=page_size,
        product_id=product_id,
        variant_id=variant_id,
        warehouse_code=warehouse_code,
    )


@router.get(
    "/low-stock",
    response_model=LowStockResponse,
    status_code=status.HTTP_200_OK,
    summary="List low-stock inventory records",
)
async def list_low_stock(
    _: Annotated[User, Depends(require_permissions(PermissionName.INVENTORY_READ))],
    service: Annotated[InventoryService, Depends(get_inventory_service)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    warehouse_code: Annotated[str | None, Query(max_length=64)] = None,
) -> LowStockResponse:
    """Return inventory items where available_quantity <= reorder_level."""
    return await service.list_low_stock(
        page=page,
        page_size=page_size,
        warehouse_code=warehouse_code,
    )


@router.get(
    "/out-of-stock",
    response_model=LowStockResponse,
    status_code=status.HTTP_200_OK,
    summary="List out-of-stock inventory records",
)
async def list_out_of_stock(
    _: Annotated[User, Depends(require_permissions(PermissionName.INVENTORY_READ))],
    service: Annotated[InventoryService, Depends(get_inventory_service)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    warehouse_code: Annotated[str | None, Query(max_length=64)] = None,
) -> LowStockResponse:
    """Return inventory items where available_quantity <= 0."""
    return await service.list_out_of_stock(
        page=page,
        page_size=page_size,
        warehouse_code=warehouse_code,
    )


@router.get(
    "/summary",
    response_model=InventorySummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get inventory summary",
)
async def get_inventory_summary(
    _: Annotated[User, Depends(require_permissions(PermissionName.INVENTORY_READ))],
    service: Annotated[InventoryService, Depends(get_inventory_service)],
    warehouse_code: Annotated[str | None, Query(max_length=64)] = None,
) -> InventorySummaryResponse:
    """Return aggregated stock totals and alert counts."""
    return await service.get_summary(warehouse_code=warehouse_code)


@router.get(
    "/reservations",
    response_model=ReservationListResponse,
    status_code=status.HTTP_200_OK,
    summary="List inventory reservations",
)
async def list_reservations(
    _: Annotated[User, Depends(require_permissions(PermissionName.INVENTORY_READ))],
    service: Annotated[InventoryService, Depends(get_inventory_service)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    inventory_id: uuid.UUID | None = None,
    reservation_status: Annotated[ReservationStatus | None, Query(alias="status")] = None,
) -> ReservationListResponse:
    """List paginated inventory reservations."""
    return await service.list_reservations(
        page=page,
        page_size=page_size,
        inventory_id=inventory_id,
        status=reservation_status,
    )


@router.post(
    "/reservations/{reservation_id}/release",
    response_model=StockReservationResponse,
    status_code=status.HTTP_200_OK,
    summary="Release an active reservation",
    responses={
        404: {"description": "Reservation not found"},
        409: {"description": "Invalid state"},
    },
)
async def release_reservation(
    reservation_id: uuid.UUID,
    payload: StockReleaseRequest,
    actor: Annotated[User, Depends(require_permissions(PermissionName.INVENTORY_MANAGE))],
    service: Annotated[InventoryService, Depends(get_inventory_service)],
) -> StockReservationResponse:
    """Release reserved stock without reducing on_hand_quantity."""
    return await service.release_reservation(
        reservation_id,
        payload,
        actor_id=actor.id,
    )


@router.post(
    "/reservations/{reservation_id}/confirm",
    response_model=StockReservationResponse,
    status_code=status.HTTP_200_OK,
    summary="Confirm an active reservation and deduct stock",
    responses={
        404: {"description": "Reservation not found"},
        409: {"description": "Invalid state"},
    },
)
async def confirm_reservation(
    reservation_id: uuid.UUID,
    payload: StockConfirmationRequest,
    actor: Annotated[User, Depends(require_permissions(PermissionName.INVENTORY_MANAGE))],
    service: Annotated[InventoryService, Depends(get_inventory_service)],
) -> StockReservationResponse:
    """Confirm a reservation and deduct physical stock atomically."""
    return await service.confirm_reservation(
        reservation_id,
        payload,
        actor_id=actor.id,
    )


@router.get(
    "/product/{product_id}",
    response_model=list[InventoryResponse],
    status_code=status.HTTP_200_OK,
    summary="Get stock for a product",
)
async def get_product_inventory(
    product_id: uuid.UUID,
    _: Annotated[User, Depends(require_permissions(PermissionName.INVENTORY_READ))],
    service: Annotated[InventoryService, Depends(get_inventory_service)],
    variant_id: uuid.UUID | None = None,
    warehouse_code: Annotated[str | None, Query(max_length=64)] = None,
) -> list[InventoryResponse]:
    """Return all warehouse stock records for a given product."""
    return await service.get_product_inventory(
        product_id,
        variant_id=variant_id,
        warehouse_code=warehouse_code,
    )


@router.get(
    "/{inventory_id}",
    response_model=InventoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get inventory details",
    responses={404: {"description": "Inventory record not found"}},
)
async def get_inventory(
    inventory_id: uuid.UUID,
    _: Annotated[User, Depends(require_permissions(PermissionName.INVENTORY_READ))],
    service: Annotated[InventoryService, Depends(get_inventory_service)],
) -> InventoryResponse:
    """Retrieve a single inventory record by UUID."""
    return await service.get_inventory(inventory_id)


@router.patch(
    "/{inventory_id}",
    response_model=InventoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Update inventory settings",
    responses={404: {"description": "Inventory record not found"}},
)
async def update_inventory(
    inventory_id: uuid.UUID,
    payload: InventoryUpdate,
    _: Annotated[User, Depends(require_permissions(PermissionName.INVENTORY_MANAGE))],
    service: Annotated[InventoryService, Depends(get_inventory_service)],
) -> InventoryResponse:
    """Update non-ledger inventory settings such as reorder_level."""
    return await service.update_inventory(inventory_id, payload)


@router.post(
    "/{inventory_id}/receive",
    response_model=InventoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Receive stock",
)
async def receive_stock(
    inventory_id: uuid.UUID,
    payload: StockReceiveRequest,
    actor: Annotated[User, Depends(require_permissions(PermissionName.INVENTORY_MANAGE))],
    service: Annotated[InventoryService, Depends(get_inventory_service)],
) -> InventoryResponse:
    """Receive physical stock and append an immutable transaction."""
    return await service.receive_stock(inventory_id, payload, actor_id=actor.id)


@router.post(
    "/{inventory_id}/adjust",
    response_model=InventoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Adjust stock",
)
async def adjust_stock(
    inventory_id: uuid.UUID,
    payload: StockAdjustmentRequest,
    actor: Annotated[User, Depends(require_permissions(PermissionName.INVENTORY_MANAGE))],
    service: Annotated[InventoryService, Depends(get_inventory_service)],
) -> InventoryResponse:
    """Apply an authorized stock correction (requires reason)."""
    return await service.adjust_stock(inventory_id, payload, actor_id=actor.id)


@router.post(
    "/{inventory_id}/reserve",
    response_model=StockReservationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Reserve available stock",
)
async def reserve_stock(
    inventory_id: uuid.UUID,
    payload: StockReservationRequest,
    actor: Annotated[User, Depends(require_permissions(PermissionName.INVENTORY_MANAGE))],
    service: Annotated[InventoryService, Depends(get_inventory_service)],
) -> StockReservationResponse:
    """Atomically reserve available stock with expiration."""
    return await service.reserve_stock(inventory_id, payload, actor_id=actor.id)


@router.post(
    "/{inventory_id}/return",
    response_model=InventoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Process a stock return",
)
async def return_stock(
    inventory_id: uuid.UUID,
    payload: StockReturnRequest,
    actor: Annotated[User, Depends(require_permissions(PermissionName.INVENTORY_MANAGE))],
    service: Annotated[InventoryService, Depends(get_inventory_service)],
) -> InventoryResponse:
    """Process a return (restock only when is_restockable=true)."""
    return await service.return_stock(inventory_id, payload, actor_id=actor.id)


@router.get(
    "/{inventory_id}/transactions",
    response_model=InventoryTransactionListResponse,
    status_code=status.HTTP_200_OK,
    summary="Get inventory transaction history",
)
async def list_inventory_transactions(
    inventory_id: uuid.UUID,
    _: Annotated[User, Depends(require_permissions(PermissionName.INVENTORY_READ))],
    service: Annotated[InventoryService, Depends(get_inventory_service)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> InventoryTransactionListResponse:
    """List immutable ledger transactions for an inventory record."""
    return await service.list_transactions(
        inventory_id,
        page=page,
        page_size=page_size,
    )
