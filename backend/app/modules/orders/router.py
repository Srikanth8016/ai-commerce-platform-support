"""Customer and admin FastAPI routers for checkout and order management."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.modules.auth.dependencies import require_authenticated_user, require_permissions
from app.modules.orders.models import FulfillmentStatus, OrderStatus, PaymentStatus
from app.modules.orders.schemas import (
    AdminOrderListResponse,
    AdminOrderResponse,
    AdminOrderStatusUpdateRequest,
    CheckoutRequest,
    OrderCancelRequest,
    OrderListResponse,
    OrderResponse,
    OrderStatusHistoryResponse,
    OrderSummaryResponse,
)
from app.modules.orders.service import OrderService
from app.modules.users.constants import PermissionName
from app.modules.users.models import User

router = APIRouter(prefix="/orders", tags=["Orders"])
admin_router = APIRouter(prefix="/admin/orders", tags=["Admin Orders"])


def get_order_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> OrderService:
    """Provide an OrderService bound to the current request session."""
    return OrderService(session)


@router.post(
    "/checkout",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an order from the authenticated customer's active cart",
    responses={
        400: {"description": "Empty/expired cart or unavailable items"},
        401: {"description": "Unauthorized"},
        409: {"description": "Insufficient stock or idempotency payload mismatch"},
    },
)
async def checkout(
    payload: CheckoutRequest,
    response: Response,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[OrderService, Depends(get_order_service)],
) -> OrderResponse:
    """Convert the active cart into a pending order with atomic inventory reservation."""
    order, created = await service.checkout(user_id=current_user.id, payload=payload)
    response.status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
    return order


@router.get(
    "",
    response_model=OrderListResponse,
    status_code=status.HTTP_200_OK,
    summary="List authenticated customer's orders",
)
async def list_my_orders(
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[OrderService, Depends(get_order_service)],
    order_status: Annotated[OrderStatus | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> OrderListResponse:
    """Return paginated orders belonging to the authenticated customer."""
    return await service.list_customer_orders(
        user_id=current_user.id,
        status=order_status,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/number/{order_number}",
    response_model=OrderResponse,
    status_code=status.HTTP_200_OK,
    summary="Get an authenticated customer's order by order number",
    responses={404: {"description": "Order not found"}},
)
async def get_my_order_by_number(
    order_number: str,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[OrderService, Depends(get_order_service)],
) -> OrderResponse:
    """Fetch a customer order by human-readable order number."""
    return await service.get_customer_order_by_number(
        order_number=order_number,
        user_id=current_user.id,
    )


@router.get(
    "/{order_id}",
    response_model=OrderResponse,
    status_code=status.HTTP_200_OK,
    summary="Get an authenticated customer's order by ID",
    responses={404: {"description": "Order not found"}},
)
async def get_my_order(
    order_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[OrderService, Depends(get_order_service)],
) -> OrderResponse:
    """Fetch a customer order by UUID."""
    return await service.get_customer_order(order_id=order_id, user_id=current_user.id)


@router.post(
    "/{order_id}/cancel",
    response_model=OrderResponse,
    status_code=status.HTTP_200_OK,
    summary="Cancel a customer order (pending or confirmed)",
    responses={
        404: {"description": "Order not found"},
        409: {"description": "Order cannot be cancelled in its current status"},
    },
)
async def cancel_my_order(
    order_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[OrderService, Depends(get_order_service)],
    payload: OrderCancelRequest | None = None,
) -> OrderResponse:
    """Cancel an eligible customer order and release active stock reservations."""
    return await service.cancel_customer_order(
        order_id=order_id,
        user_id=current_user.id,
        payload=payload or OrderCancelRequest(),
    )


@router.get(
    "/{order_id}/history",
    response_model=list[OrderStatusHistoryResponse],
    status_code=status.HTTP_200_OK,
    summary="Get status history for a customer's order",
    responses={404: {"description": "Order not found"}},
)
async def get_my_order_history(
    order_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[OrderService, Depends(get_order_service)],
) -> list[OrderStatusHistoryResponse]:
    """Return immutable status history entries for a customer's order."""
    return await service.get_customer_order_history(
        order_id=order_id,
        user_id=current_user.id,
    )


@admin_router.get(
    "",
    response_model=AdminOrderListResponse,
    status_code=status.HTTP_200_OK,
    summary="List all orders with filters (Admin only)",
    dependencies=[Depends(require_permissions(PermissionName.ORDERS_READ))],
)
async def list_admin_orders(
    service: Annotated[OrderService, Depends(get_order_service)],
    order_status: Annotated[OrderStatus | None, Query(alias="status")] = None,
    payment_status: Annotated[PaymentStatus | None, Query()] = None,
    fulfillment_status: Annotated[FulfillmentStatus | None, Query()] = None,
    user_id: Annotated[uuid.UUID | None, Query()] = None,
    order_number: Annotated[str | None, Query(max_length=64)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AdminOrderListResponse:
    """List paginated orders across all customers for administrators."""
    return await service.list_admin_orders(
        status=order_status,
        payment_status=payment_status,
        fulfillment_status=fulfillment_status,
        user_id=user_id,
        order_number=order_number,
        limit=limit,
        offset=offset,
    )


@admin_router.get(
    "/summary",
    response_model=OrderSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get order operational summary (Admin only)",
    dependencies=[Depends(require_permissions(PermissionName.ORDERS_READ))],
)
async def get_admin_order_summary(
    service: Annotated[OrderService, Depends(get_order_service)],
) -> OrderSummaryResponse:
    """Return aggregate order counts and gross totals by status."""
    return await service.get_admin_summary()


@admin_router.get(
    "/{order_id}",
    response_model=AdminOrderResponse,
    status_code=status.HTTP_200_OK,
    summary="Get full order details and audit trail (Admin only)",
    dependencies=[Depends(require_permissions(PermissionName.ORDERS_READ))],
    responses={404: {"description": "Order not found"}},
)
async def get_admin_order(
    order_id: uuid.UUID,
    service: Annotated[OrderService, Depends(get_order_service)],
) -> AdminOrderResponse:
    """Fetch complete order details including status history for administrators."""
    return await service.get_admin_order(order_id=order_id)


@admin_router.patch(
    "/{order_id}/status",
    response_model=AdminOrderResponse,
    status_code=status.HTTP_200_OK,
    summary="Transition order lifecycle status (Admin only)",
    responses={
        404: {"description": "Order not found"},
        409: {"description": "Invalid order status transition"},
    },
)
async def update_admin_order_status(
    order_id: uuid.UUID,
    payload: AdminOrderStatusUpdateRequest,
    current_user: Annotated[
        User,
        Depends(require_permissions(PermissionName.ORDERS_MANAGE)),
    ],
    service: Annotated[OrderService, Depends(get_order_service)],
) -> AdminOrderResponse:
    """Transition an order's status using the validated state machine."""
    return await service.transition_order_status(
        order_id=order_id,
        actor_id=current_user.id,
        payload=payload,
    )
