"""Admin FastAPI routers for Customers Directory and Users Directory compatibility."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.modules.auth.dependencies import require_permissions
from app.modules.customers.schemas import (
    AccountStatusActionRequest,
    AdminCustomerDetailResponse,
    AdminCustomerListResponse,
    CustomerSortBy,
    SortOrder,
)
from app.modules.customers.service import CustomerDirectoryService
from app.modules.users.constants import PermissionName
from app.modules.users.models import AccountStatus, User

admin_customers_router = APIRouter(
    prefix="/admin/customers", tags=["Admin Customers"]
)
admin_users_router = APIRouter(
    prefix="/admin/users", tags=["Admin Users"]
)


def get_customer_directory_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> CustomerDirectoryService:
    """Provide a CustomerDirectoryService bound to the current request session."""
    return CustomerDirectoryService(session)


@admin_customers_router.get(
    "",
    response_model=AdminCustomerListResponse,
    status_code=status.HTTP_200_OK,
    summary="List customers and platform users with search, filters, and sorting (Admin only)",
    dependencies=[Depends(require_permissions(PermissionName.ADMIN_USERS_MANAGE))],
)
async def list_admin_customers(
    service: Annotated[CustomerDirectoryService, Depends(get_customer_directory_service)],
    search: Annotated[str | None, Query(max_length=200)] = None,
    role: Annotated[str | None, Query(max_length=64)] = None,
    account_status: Annotated[AccountStatus | None, Query(alias="status")] = None,
    is_active: Annotated[bool | None, Query()] = None,
    registered_from: Annotated[datetime | None, Query()] = None,
    registered_to: Annotated[datetime | None, Query()] = None,
    sort_by: Annotated[CustomerSortBy, Query()] = "created_at",
    sort_order: Annotated[SortOrder, Query()] = "desc",
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AdminCustomerListResponse:
    """List paginated customer/user directory entries for administrators."""
    return await service.list_directory(
        search=search,
        role=role,
        status=account_status,
        is_active=is_active,
        registered_from=registered_from,
        registered_to=registered_to,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
        offset=offset,
    )


@admin_users_router.get(
    "",
    response_model=AdminCustomerListResponse,
    status_code=status.HTTP_200_OK,
    summary="Admin users directory compatibility endpoint",
    dependencies=[Depends(require_permissions(PermissionName.ADMIN_USERS_MANAGE))],
)
async def list_admin_users(
    service: Annotated[CustomerDirectoryService, Depends(get_customer_directory_service)],
    search: Annotated[str | None, Query(max_length=200)] = None,
    role: Annotated[str | None, Query(max_length=64)] = None,
    account_status: Annotated[AccountStatus | None, Query(alias="status")] = None,
    is_active: Annotated[bool | None, Query()] = None,
    registered_from: Annotated[datetime | None, Query()] = None,
    registered_to: Annotated[datetime | None, Query()] = None,
    sort_by: Annotated[CustomerSortBy, Query()] = "created_at",
    sort_order: Annotated[SortOrder, Query()] = "desc",
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AdminCustomerListResponse:
    """Compatibility alias for /admin/customers reusing CustomerDirectoryService."""
    return await service.list_directory(
        search=search,
        role=role,
        status=account_status,
        is_active=is_active,
        registered_from=registered_from,
        registered_to=registered_to,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
        offset=offset,
    )


@admin_customers_router.get(
    "/{customer_id}",
    response_model=AdminCustomerDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Get customer profile, roles, order/support summaries, and status history (Admin only)",
    dependencies=[Depends(require_permissions(PermissionName.ADMIN_USERS_MANAGE))],
    responses={404: {"description": "Customer not found"}},
)
async def get_admin_customer_detail(
    customer_id: uuid.UUID,
    service: Annotated[CustomerDirectoryService, Depends(get_customer_directory_service)],
) -> AdminCustomerDetailResponse:
    """Retrieve safe customer profile and cross-module operational summaries."""
    return await service.get_customer_detail(customer_id)


@admin_customers_router.post(
    "/{customer_id}/suspend",
    response_model=AdminCustomerDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Suspend a customer or user account and revoke active sessions (Admin only)",
    responses={
        404: {"description": "Customer not found"},
        409: {"description": "Invalid status transition or last active administrator"},
    },
)
async def suspend_admin_customer(
    customer_id: uuid.UUID,
    current_user: Annotated[
        User, Depends(require_permissions(PermissionName.ADMIN_USERS_MANAGE))
    ],
    service: Annotated[CustomerDirectoryService, Depends(get_customer_directory_service)],
    payload: AccountStatusActionRequest | None = None,
) -> AdminCustomerDetailResponse:
    """Suspend an active account and revoke its refresh tokens."""
    return await service.suspend_customer(
        customer_id=customer_id,
        actor_id=current_user.id,
        reason=payload.reason if payload else None,
    )


@admin_customers_router.post(
    "/{customer_id}/reactivate",
    response_model=AdminCustomerDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Reactivate a suspended customer or user account (Admin only)",
    responses={
        404: {"description": "Customer not found"},
        409: {"description": "Invalid status transition"},
    },
)
async def reactivate_admin_customer(
    customer_id: uuid.UUID,
    current_user: Annotated[
        User, Depends(require_permissions(PermissionName.ADMIN_USERS_MANAGE))
    ],
    service: Annotated[CustomerDirectoryService, Depends(get_customer_directory_service)],
    payload: AccountStatusActionRequest | None = None,
) -> AdminCustomerDetailResponse:
    """Reactivate a suspended account."""
    return await service.reactivate_customer(
        customer_id=customer_id,
        actor_id=current_user.id,
        reason=payload.reason if payload else None,
    )


@admin_customers_router.post(
    "/{customer_id}/deactivate",
    response_model=AdminCustomerDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Deactivate and anonymize a customer or user account (Admin only)",
    responses={
        404: {"description": "Customer not found"},
        409: {"description": "Invalid status transition or last active administrator"},
    },
)
async def deactivate_admin_customer(
    customer_id: uuid.UUID,
    current_user: Annotated[
        User, Depends(require_permissions(PermissionName.ADMIN_USERS_MANAGE))
    ],
    service: Annotated[CustomerDirectoryService, Depends(get_customer_directory_service)],
    payload: AccountStatusActionRequest | None = None,
) -> AdminCustomerDetailResponse:
    """Deactivate and anonymize an account while revoking all refresh tokens."""
    return await service.deactivate_customer(
        customer_id=customer_id,
        actor_id=current_user.id,
        reason=payload.reason if payload else None,
    )
