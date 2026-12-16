"""Customer and admin FastAPI routers for refund queries and audit history."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.modules.auth.dependencies import require_authenticated_user, require_permissions
from app.modules.payments.providers import PaymentProvider
from app.modules.payments.router import get_configured_payment_provider
from app.modules.refunds.models import RefundStatus
from app.modules.refunds.schemas import (
    RefundListResponse,
    RefundResponse,
    RefundTransactionResponse,
)
from app.modules.refunds.service import RefundService
from app.modules.users.constants import PermissionName
from app.modules.users.models import User

router = APIRouter(prefix="/refunds", tags=["Refunds"])
admin_router = APIRouter(prefix="/admin/refunds", tags=["Admin Refunds"])


def get_refund_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    provider: Annotated[PaymentProvider, Depends(get_configured_payment_provider)],
) -> RefundService:
    """Provide a RefundService bound to the current request session and provider."""
    return RefundService(session=session, provider=provider)


@router.get(
    "",
    response_model=RefundListResponse,
    status_code=status.HTTP_200_OK,
    summary="List authenticated customer's refunds",
)
async def list_my_refunds(
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[RefundService, Depends(get_refund_service)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> RefundListResponse:
    """Return paginated refunds belonging to the authenticated customer."""
    return await service.list_customer_refunds(
        user_id=current_user.id,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{refund_id}",
    response_model=RefundResponse,
    status_code=status.HTTP_200_OK,
    summary="Get authenticated customer's refund by ID",
)
async def get_my_refund(
    refund_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[RefundService, Depends(get_refund_service)],
) -> RefundResponse:
    """Fetch a refund owned by the authenticated customer."""
    return await service.get_customer_refund(refund_id=refund_id, user_id=current_user.id)


@admin_router.get(
    "",
    response_model=RefundListResponse,
    status_code=status.HTTP_200_OK,
    summary="List all refunds with filters (Admin & Support Agent)",
    dependencies=[Depends(require_permissions(PermissionName.REFUNDS_READ))],
)
async def list_admin_refunds(
    service: Annotated[RefundService, Depends(get_refund_service)],
    order_id: Annotated[uuid.UUID | None, Query()] = None,
    refund_status: Annotated[RefundStatus | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> RefundListResponse:
    """List paginated refunds for authorized staff."""
    return await service.list_admin_refunds(
        order_id=order_id,
        status=refund_status,
        limit=limit,
        offset=offset,
    )


@admin_router.get(
    "/{refund_id}",
    response_model=RefundResponse,
    status_code=status.HTTP_200_OK,
    summary="Get full refund details (Admin & Support Agent)",
    dependencies=[Depends(require_permissions(PermissionName.REFUNDS_READ))],
)
async def get_admin_refund(
    refund_id: uuid.UUID,
    service: Annotated[RefundService, Depends(get_refund_service)],
) -> RefundResponse:
    """Fetch refund details for authorized staff."""
    return await service.get_admin_refund(refund_id=refund_id)


@admin_router.get(
    "/{refund_id}/transactions",
    response_model=list[RefundTransactionResponse],
    status_code=status.HTTP_200_OK,
    summary="Get append-only refund transaction history (Admin & Support Agent)",
    dependencies=[Depends(require_permissions(PermissionName.REFUNDS_READ))],
)
async def get_admin_refund_transactions(
    refund_id: uuid.UUID,
    service: Annotated[RefundService, Depends(get_refund_service)],
) -> list[RefundTransactionResponse]:
    """Retrieve immutable financial transaction history for a refund."""
    return await service.list_admin_refund_transactions(refund_id=refund_id)
