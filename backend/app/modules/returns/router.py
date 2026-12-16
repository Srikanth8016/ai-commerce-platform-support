"""Customer and admin FastAPI routers for return requests and inspections."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.modules.auth.dependencies import require_authenticated_user, require_permissions
from app.modules.payments.providers import PaymentProvider
from app.modules.payments.router import get_configured_payment_provider
from app.modules.refunds.schemas import RefundCreateForReturnRequest, RefundResponse
from app.modules.refunds.service import RefundService
from app.modules.returns.models import ReturnStatus
from app.modules.returns.schemas import (
    ReturnApproveRequest,
    ReturnCancelRequest,
    ReturnCompleteRequest,
    ReturnInspectRequest,
    ReturnListResponse,
    ReturnReceiveRequest,
    ReturnRejectRequest,
    ReturnRequestCreate,
    ReturnRequestResponse,
    ReturnStatusHistoryResponse,
)
from app.modules.returns.service import ReturnService
from app.modules.users.constants import PermissionName
from app.modules.users.models import User

router = APIRouter(prefix="/returns", tags=["Returns"])
admin_router = APIRouter(prefix="/admin/returns", tags=["Admin Returns"])


def get_return_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ReturnService:
    """Provide a ReturnService bound to the current request session."""
    return ReturnService(session)


@router.post(
    "",
    response_model=ReturnRequestResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a return request for a delivered customer order",
)
async def create_return_request(
    payload: ReturnRequestCreate,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[ReturnService, Depends(get_return_service)],
) -> ReturnRequestResponse:
    """Validate return policy and create a customer return request."""
    return await service.create_return_request(user_id=current_user.id, payload=payload)


@router.get(
    "",
    response_model=ReturnListResponse,
    status_code=status.HTTP_200_OK,
    summary="List authenticated customer's return requests",
)
async def list_my_returns(
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[ReturnService, Depends(get_return_service)],
    return_status: Annotated[ReturnStatus | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ReturnListResponse:
    """Return paginated return requests owned by the customer."""
    return await service.list_customer_returns(
        user_id=current_user.id,
        status=return_status,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{return_id}",
    response_model=ReturnRequestResponse,
    status_code=status.HTTP_200_OK,
    summary="Get authenticated customer's return request by ID",
)
async def get_my_return(
    return_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[ReturnService, Depends(get_return_service)],
) -> ReturnRequestResponse:
    """Fetch a customer return request with ownership verification."""
    return await service.get_customer_return(return_id=return_id, user_id=current_user.id)


@router.get(
    "/{return_id}/history",
    response_model=list[ReturnStatusHistoryResponse],
    status_code=status.HTTP_200_OK,
    summary="Get status history for a customer's return request",
)
async def get_my_return_history(
    return_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[ReturnService, Depends(get_return_service)],
) -> list[ReturnStatusHistoryResponse]:
    """Fetch append-only return status history."""
    return await service.get_customer_return_history(
        return_id=return_id,
        user_id=current_user.id,
    )


@router.post(
    "/{return_id}/cancel",
    response_model=ReturnRequestResponse,
    status_code=status.HTTP_200_OK,
    summary="Cancel an eligible customer return request",
)
async def cancel_my_return(
    return_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[ReturnService, Depends(get_return_service)],
    payload: ReturnCancelRequest | None = None,
) -> ReturnRequestResponse:
    """Cancel a return request in requested or approved status."""
    return await service.cancel_customer_return(
        return_id=return_id,
        user_id=current_user.id,
        payload=payload or ReturnCancelRequest(),
    )


@admin_router.get(
    "",
    response_model=ReturnListResponse,
    status_code=status.HTTP_200_OK,
    summary="List return requests with filters (Admin & Support Agent)",
    dependencies=[Depends(require_permissions(PermissionName.RETURNS_READ))],
)
async def list_admin_returns(
    service: Annotated[ReturnService, Depends(get_return_service)],
    order_id: Annotated[uuid.UUID | None, Query()] = None,
    user_id: Annotated[uuid.UUID | None, Query()] = None,
    return_status: Annotated[ReturnStatus | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ReturnListResponse:
    """List paginated return requests for authorized staff."""
    return await service.list_admin_returns(
        order_id=order_id,
        user_id=user_id,
        status=return_status,
        limit=limit,
        offset=offset,
    )


@admin_router.get(
    "/{return_id}",
    response_model=ReturnRequestResponse,
    status_code=status.HTTP_200_OK,
    summary="Get full return details (Admin & Support Agent)",
    dependencies=[Depends(require_permissions(PermissionName.RETURNS_READ))],
)
async def get_admin_return(
    return_id: uuid.UUID,
    service: Annotated[ReturnService, Depends(get_return_service)],
) -> ReturnRequestResponse:
    """Fetch return request details for authorized staff."""
    return await service.get_admin_return(return_id=return_id)


@admin_router.post(
    "/{return_id}/approve",
    response_model=ReturnRequestResponse,
    status_code=status.HTTP_200_OK,
    summary="Approve a return request (Admin only)",
)
async def approve_return(
    return_id: uuid.UUID,
    current_user: Annotated[
        User,
        Depends(require_permissions(PermissionName.RETURNS_MANAGE)),
    ],
    service: Annotated[ReturnService, Depends(get_return_service)],
    payload: ReturnApproveRequest | None = None,
) -> ReturnRequestResponse:
    """Approve a requested return and optionally record return shipment tracking."""
    return await service.approve_return(
        return_id=return_id,
        actor_id=current_user.id,
        payload=payload or ReturnApproveRequest(),
    )


@admin_router.post(
    "/{return_id}/reject",
    response_model=ReturnRequestResponse,
    status_code=status.HTTP_200_OK,
    summary="Reject a return request with mandatory reason (Admin only)",
)
async def reject_return(
    return_id: uuid.UUID,
    payload: ReturnRejectRequest,
    current_user: Annotated[
        User,
        Depends(require_permissions(PermissionName.RETURNS_MANAGE)),
    ],
    service: Annotated[ReturnService, Depends(get_return_service)],
) -> ReturnRequestResponse:
    """Reject a return request."""
    return await service.reject_return(
        return_id=return_id,
        actor_id=current_user.id,
        payload=payload,
    )


@admin_router.post(
    "/{return_id}/receive",
    response_model=ReturnRequestResponse,
    status_code=status.HTTP_200_OK,
    summary="Mark returned items as physically received (Admin only)",
)
async def receive_return(
    return_id: uuid.UUID,
    current_user: Annotated[
        User,
        Depends(require_permissions(PermissionName.RETURNS_MANAGE)),
    ],
    service: Annotated[ReturnService, Depends(get_return_service)],
    payload: ReturnReceiveRequest | None = None,
) -> ReturnRequestResponse:
    """Mark an approved return as physically received."""
    return await service.receive_return(
        return_id=return_id,
        actor_id=current_user.id,
        payload=payload or ReturnReceiveRequest(),
    )


@admin_router.post(
    "/{return_id}/inspect",
    response_model=ReturnRequestResponse,
    status_code=status.HTTP_200_OK,
    summary="Inspect received items and restock sellable accepted units (Admin only)",
)
async def inspect_return(
    return_id: uuid.UUID,
    payload: ReturnInspectRequest,
    current_user: Annotated[
        User,
        Depends(require_permissions(PermissionName.RETURNS_MANAGE)),
    ],
    service: Annotated[ReturnService, Depends(get_return_service)],
) -> ReturnRequestResponse:
    """Record warehouse inspection outcomes and restock accepted sellable quantities."""
    return await service.inspect_return(
        return_id=return_id,
        actor_id=current_user.id,
        payload=payload,
    )


@admin_router.post(
    "/{return_id}/complete",
    response_model=ReturnRequestResponse,
    status_code=status.HTTP_200_OK,
    summary="Complete return processing (Admin only)",
)
async def complete_return(
    return_id: uuid.UUID,
    current_user: Annotated[
        User,
        Depends(require_permissions(PermissionName.RETURNS_MANAGE)),
    ],
    service: Annotated[ReturnService, Depends(get_return_service)],
    payload: ReturnCompleteRequest | None = None,
) -> ReturnRequestResponse:
    """Mark an approved_for_refund or partially_completed return as completed."""
    return await service.complete_return(
        return_id=return_id,
        actor_id=current_user.id,
        payload=payload or ReturnCompleteRequest(),
    )


@admin_router.post(
    "/{return_id}/refund",
    response_model=RefundResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Issue backend-calculated refund for an eligible return (Admin only)",
)
async def issue_refund_for_return(
    return_id: uuid.UUID,
    payload: RefundCreateForReturnRequest,
    response: Response,
    current_user: Annotated[
        User,
        Depends(require_permissions(PermissionName.REFUNDS_ISSUE)),
    ],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    provider: Annotated[PaymentProvider, Depends(get_configured_payment_provider)],
) -> RefundResponse:
    """Calculate eligible refund amount and submit refund via payment provider."""
    refund_service = RefundService(session=session, provider=provider)
    refund, created = await refund_service.issue_refund_for_return(
        return_id=return_id,
        actor_id=current_user.id,
        payload=payload,
    )
    response.status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
    return refund
