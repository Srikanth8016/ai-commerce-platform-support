"""Customer and admin FastAPI routers for support tickets and replies."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.modules.auth.dependencies import require_authenticated_user, require_roles
from app.modules.support.models import SupportTicketStatus
from app.modules.support.schemas import (
    SupportTicketAdminUpdateRequest,
    SupportTicketCreateRequest,
    SupportTicketListResponse,
    SupportTicketReplyRequest,
    SupportTicketResponse,
)
from app.modules.support.service import SupportService
from app.modules.users.models import User

router = APIRouter(prefix="/support/tickets", tags=["Support"])
admin_router = APIRouter(
    prefix="/admin/support/tickets", tags=["Admin Support"]
)


def get_support_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> SupportService:
    """Provide a SupportService bound to the current request session."""
    return SupportService(session)


@router.post(
    "",
    response_model=SupportTicketResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_support_ticket(
    payload: SupportTicketCreateRequest,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[SupportService, Depends(get_support_service)],
) -> SupportTicketResponse:
    """Create a new support ticket for the authenticated customer."""
    ticket = await service.create_customer_ticket(current_user.id, payload)
    return SupportTicketResponse.model_validate(ticket)


@router.get("", response_model=SupportTicketListResponse)
async def list_my_support_tickets(
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[SupportService, Depends(get_support_service)],
    status_filter: Annotated[
        SupportTicketStatus | None, Query(alias="status")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> SupportTicketListResponse:
    """List support tickets belonging to the authenticated customer."""
    items, total = await service.list_customer_tickets(
        current_user.id,
        status=status_filter,
        limit=limit,
        offset=offset,
    )
    return SupportTicketListResponse(
        items=[SupportTicketResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{ticket_ref}", response_model=SupportTicketResponse)
async def get_my_support_ticket(
    ticket_ref: str,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[SupportService, Depends(get_support_service)],
) -> SupportTicketResponse:
    """Retrieve a customer's own support ticket by UUID or ticket number."""
    ticket = await service.get_customer_ticket(current_user.id, ticket_ref)
    return SupportTicketResponse.model_validate(ticket)


@router.post("/{ticket_ref}/replies", response_model=SupportTicketResponse)
async def reply_to_my_support_ticket(
    ticket_ref: str,
    payload: SupportTicketReplyRequest,
    current_user: Annotated[User, Depends(require_authenticated_user)],
    service: Annotated[SupportService, Depends(get_support_service)],
) -> SupportTicketResponse:
    """Post a customer reply on an owned support ticket."""
    ticket = await service.add_customer_reply(
        current_user.id, ticket_ref, payload.message
    )
    return SupportTicketResponse.model_validate(ticket)


@admin_router.get("", response_model=SupportTicketListResponse)
async def list_admin_support_tickets(
    _staff: Annotated[User, Depends(require_roles("admin", "support_agent"))],
    service: Annotated[SupportService, Depends(get_support_service)],
    status_filter: Annotated[
        SupportTicketStatus | None, Query(alias="status")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> SupportTicketListResponse:
    """List all support tickets for authorized admins and support agents."""
    items, total = await service.list_admin_tickets(
        status=status_filter, limit=limit, offset=offset
    )
    return SupportTicketListResponse(
        items=[SupportTicketResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@admin_router.get("/{ticket_ref}", response_model=SupportTicketResponse)
async def get_admin_support_ticket(
    ticket_ref: str,
    _staff: Annotated[User, Depends(require_roles("admin", "support_agent"))],
    service: Annotated[SupportService, Depends(get_support_service)],
) -> SupportTicketResponse:
    """Retrieve any support ticket by UUID or ticket number for staff."""
    ticket = await service.get_admin_ticket(ticket_ref)
    return SupportTicketResponse.model_validate(ticket)


@admin_router.patch("/{ticket_ref}", response_model=SupportTicketResponse)
async def update_admin_support_ticket(
    ticket_ref: str,
    payload: SupportTicketAdminUpdateRequest,
    _staff: Annotated[User, Depends(require_roles("admin", "support_agent"))],
    service: Annotated[SupportService, Depends(get_support_service)],
) -> SupportTicketResponse:
    """Update status, priority, or assignment on a support ticket."""
    ticket = await service.update_admin_ticket(ticket_ref, payload)
    return SupportTicketResponse.model_validate(ticket)


@admin_router.post("/{ticket_ref}/replies", response_model=SupportTicketResponse)
async def reply_as_support_staff(
    ticket_ref: str,
    payload: SupportTicketReplyRequest,
    staff_user: Annotated[User, Depends(require_roles("admin", "support_agent"))],
    service: Annotated[SupportService, Depends(get_support_service)],
) -> SupportTicketResponse:
    """Post a support staff reply on a ticket."""
    ticket = await service.add_staff_reply(
        staff_user.id, ticket_ref, payload.message
    )
    return SupportTicketResponse.model_validate(ticket)
