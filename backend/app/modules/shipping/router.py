"""Customer, admin, and carrier webhook FastAPI routers for shipping."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.modules.auth.dependencies import require_authenticated_user, require_permissions
from app.modules.shipping.models import ShipmentStatus
from app.modules.shipping.providers import ShippingProvider, get_shipping_provider
from app.modules.shipping.schemas import (
    AdminShipmentListResponse,
    AdminShipmentResponse,
    AdminTrackingEventResponse,
    CustomerShipmentResponse,
    CustomerTrackingEventResponse,
    InternalTrackingEventCreateRequest,
    ShipmentCancelRequest,
    ShipmentCreateRequest,
    ShipmentSummaryResponse,
    ShippingWebhookAckResponse,
)
from app.modules.shipping.service import ShippingService
from app.modules.shipping.webhooks import ShippingWebhookService
from app.modules.users.constants import PermissionName
from app.modules.users.models import User

router = APIRouter(prefix="/shipments", tags=["Shipments"])
webhook_router = APIRouter(prefix="/shipping/webhooks", tags=["Shipping Webhooks"])
admin_router = APIRouter(prefix="/admin/shipments", tags=["Admin Shipments"])


def get_configured_shipping_provider() -> ShippingProvider:
    """Dependency returning the configured ShippingProvider adapter."""
    return get_shipping_provider()


def get_shipping_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    provider: Annotated[ShippingProvider, Depends(get_configured_shipping_provider)],
) -> ShippingService:
    """Provide a ShippingService bound to the current request session and provider."""
    return ShippingService(session=session, provider=provider)


@router.get(
    "/order/{order_id}",
    response_model=list[CustomerShipmentResponse],
    status_code=status.HTTP_200_OK,
    summary="List shipments for an authenticated customer's order",
    responses={404: {"description": "Order not found"}},
)
async def list_my_order_shipments(
    order_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[ShippingService, Depends(get_shipping_service)],
) -> list[CustomerShipmentResponse]:
    """Return customer-safe shipments for the authenticated customer's order."""
    return await service.list_customer_order_shipments(
        order_id=order_id,
        user_id=current_user.id,
    )


@router.get(
    "/{shipment_id}",
    response_model=CustomerShipmentResponse,
    status_code=status.HTTP_200_OK,
    summary="Get customer-safe shipment details",
    responses={404: {"description": "Shipment not found"}},
)
async def get_my_shipment(
    shipment_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[ShippingService, Depends(get_shipping_service)],
) -> CustomerShipmentResponse:
    """Retrieve shipment details with customer ownership verification."""
    return await service.get_customer_shipment(
        shipment_id=shipment_id,
        user_id=current_user.id,
    )


@router.get(
    "/{shipment_id}/tracking",
    response_model=list[CustomerTrackingEventResponse],
    status_code=status.HTTP_200_OK,
    summary="Get customer-safe shipment tracking timeline",
    responses={404: {"description": "Shipment not found"}},
)
async def get_my_shipment_tracking(
    shipment_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[ShippingService, Depends(get_shipping_service)],
) -> list[CustomerTrackingEventResponse]:
    """Retrieve tracking events for an owned shipment without internal metadata."""
    return await service.get_customer_tracking(
        shipment_id=shipment_id,
        user_id=current_user.id,
    )


@webhook_router.post(
    "/{provider}",
    response_model=ShippingWebhookAckResponse,
    status_code=status.HTTP_200_OK,
    summary="Receive and verify carrier tracking webhooks",
    responses={
        400: {"description": "Malformed payload or unsupported carrier"},
        401: {"description": "Invalid webhook signature or expired timestamp"},
    },
)
async def receive_shipping_webhook(
    provider: str,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ShippingWebhookAckResponse:
    """Verify carrier webhook signature and process tracking update idempotently."""
    raw_body = await request.body()
    adapter = get_shipping_provider(provider)
    webhook_service = ShippingWebhookService(session=session, provider=adapter)
    return await webhook_service.process_webhook(
        raw_body=raw_body,
        headers=request.headers,
    )


@admin_router.get(
    "/summary",
    response_model=ShipmentSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get shipment counts grouped by status (Admin & Support Agent)",
    dependencies=[Depends(require_permissions(PermissionName.SHIPPING_READ))],
)
async def get_admin_shipment_summary(
    service: Annotated[ShippingService, Depends(get_shipping_service)],
) -> ShipmentSummaryResponse:
    """Return shipment operational counts by status."""
    return await service.get_admin_summary()


@admin_router.post(
    "",
    response_model=AdminShipmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a full or partial shipment for an eligible order (Admin only)",
    responses={
        400: {"description": "Invalid items, carrier, or address snapshot"},
        404: {"description": "Order not found"},
        409: {"description": "Ineligible order/payment status or excess quantity"},
    },
)
async def create_shipment(
    payload: ShipmentCreateRequest,
    current_user: Annotated[
        User,
        Depends(require_permissions(PermissionName.SHIPPING_MANAGE)),
    ],
    service: Annotated[ShippingService, Depends(get_shipping_service)],
) -> AdminShipmentResponse:
    """Create a shipment allocating specific order item quantities."""
    return await service.create_shipment(payload=payload, actor_id=current_user.id)


@admin_router.get(
    "",
    response_model=AdminShipmentListResponse,
    status_code=status.HTTP_200_OK,
    summary="List shipments with pagination and filters (Admin & Support Agent)",
    dependencies=[Depends(require_permissions(PermissionName.SHIPPING_READ))],
)
async def list_admin_shipments(
    service: Annotated[ShippingService, Depends(get_shipping_service)],
    order_id: Annotated[uuid.UUID | None, Query()] = None,
    shipment_status: Annotated[ShipmentStatus | None, Query(alias="status")] = None,
    carrier_code: Annotated[str | None, Query(max_length=32)] = None,
    tracking_number: Annotated[str | None, Query(max_length=128)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AdminShipmentListResponse:
    """List paginated shipments for authorized staff."""
    return await service.list_admin_shipments(
        order_id=order_id,
        status=shipment_status,
        carrier_code=carrier_code,
        tracking_number=tracking_number,
        limit=limit,
        offset=offset,
    )


@admin_router.get(
    "/{shipment_id}",
    response_model=AdminShipmentResponse,
    status_code=status.HTTP_200_OK,
    summary="Get full shipment details (Admin & Support Agent)",
    dependencies=[Depends(require_permissions(PermissionName.SHIPPING_READ))],
    responses={404: {"description": "Shipment not found"}},
)
async def get_admin_shipment(
    shipment_id: uuid.UUID,
    service: Annotated[ShippingService, Depends(get_shipping_service)],
) -> AdminShipmentResponse:
    """Retrieve full shipment details for authorized staff."""
    return await service.get_admin_shipment(shipment_id=shipment_id)


@admin_router.post(
    "/{shipment_id}/pack",
    response_model=AdminShipmentResponse,
    status_code=status.HTTP_200_OK,
    summary="Mark shipment as packed (Admin only)",
)
async def pack_shipment(
    shipment_id: uuid.UUID,
    current_user: Annotated[
        User,
        Depends(require_permissions(PermissionName.SHIPPING_MANAGE)),
    ],
    service: Annotated[ShippingService, Depends(get_shipping_service)],
) -> AdminShipmentResponse:
    """Mark a pending or ready_to_ship shipment as packed."""
    return await service.pack_shipment(shipment_id=shipment_id, actor_id=current_user.id)


@admin_router.post(
    "/{shipment_id}/dispatch",
    response_model=AdminShipmentResponse,
    status_code=status.HTTP_200_OK,
    summary="Dispatch a packed shipment via configured carrier (Admin only)",
)
async def dispatch_shipment(
    shipment_id: uuid.UUID,
    current_user: Annotated[
        User,
        Depends(require_permissions(PermissionName.SHIPPING_MANAGE)),
    ],
    service: Annotated[ShippingService, Depends(get_shipping_service)],
) -> AdminShipmentResponse:
    """Dispatch a packed shipment and recalculate order fulfillment status."""
    return await service.dispatch_shipment(shipment_id=shipment_id, actor_id=current_user.id)


@admin_router.post(
    "/{shipment_id}/cancel",
    response_model=AdminShipmentResponse,
    status_code=status.HTTP_200_OK,
    summary="Cancel an eligible pre-dispatch shipment (Admin only)",
)
async def cancel_shipment(
    shipment_id: uuid.UUID,
    current_user: Annotated[
        User,
        Depends(require_permissions(PermissionName.SHIPPING_MANAGE)),
    ],
    service: Annotated[ShippingService, Depends(get_shipping_service)],
    payload: ShipmentCancelRequest | None = None,
) -> AdminShipmentResponse:
    """Cancel an eligible pre-dispatch shipment."""
    return await service.cancel_shipment(
        shipment_id=shipment_id,
        actor_id=current_user.id,
        payload=payload or ShipmentCancelRequest(),
    )


@admin_router.post(
    "/{shipment_id}/events",
    response_model=AdminShipmentResponse,
    status_code=status.HTTP_200_OK,
    summary="Record an authorized internal tracking event (Admin only)",
)
async def record_internal_tracking_event(
    shipment_id: uuid.UUID,
    payload: InternalTrackingEventCreateRequest,
    current_user: Annotated[
        User,
        Depends(require_permissions(PermissionName.SHIPPING_MANAGE)),
    ],
    service: Annotated[ShippingService, Depends(get_shipping_service)],
) -> AdminShipmentResponse:
    """Record an internal tracking event and update shipment/order status."""
    return await service.record_internal_event(
        shipment_id=shipment_id,
        actor_id=current_user.id,
        payload=payload,
    )


@admin_router.get(
    "/{shipment_id}/tracking",
    response_model=list[AdminTrackingEventResponse],
    status_code=status.HTTP_200_OK,
    summary="Get full tracking history (Admin & Support Agent)",
    dependencies=[Depends(require_permissions(PermissionName.SHIPPING_READ))],
)
async def get_admin_shipment_tracking(
    shipment_id: uuid.UUID,
    service: Annotated[ShippingService, Depends(get_shipping_service)],
) -> list[AdminTrackingEventResponse]:
    """Retrieve full tracking timeline including actor and provider event IDs."""
    shipment = await service.get_admin_shipment(shipment_id=shipment_id)
    return shipment.tracking_events
