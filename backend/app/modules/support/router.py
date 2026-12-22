"""Customer and admin FastAPI routers for support tickets, messages, and escalations."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.modules.auth.dependencies import require_authenticated_user, require_roles
from app.modules.support.models import SupportTicketPriority, SupportTicketStatus
from app.modules.support.schemas import (
    SupportEscalationResponse,
    SupportTicketAdminDetailResponse,
    SupportTicketAdminUpdateRequest,
    SupportTicketCreateRequest,
    SupportTicketEscalateRequest,
    SupportTicketEscalateResponse,
    SupportTicketListResponse,
    SupportTicketMessageCreateRequest,
    SupportTicketMessageResponse,
    SupportTicketReplyRequest,
    SupportTicketResponse,
    SupportTicketSummaryResponse,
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
    return SupportTicketResponse.from_ticket(ticket, include_internal=False)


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
        items=[
            SupportTicketResponse.from_ticket(item, include_internal=False)
            for item in items
        ],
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
    return SupportTicketResponse.from_ticket(ticket, include_internal=False)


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
    return SupportTicketResponse.from_ticket(ticket, include_internal=False)


@admin_router.get(
    "/summary",
    response_model=SupportTicketSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get support operations KPI summary (Admin & Support Agent)",
)
async def get_admin_support_summary(
    _staff: Annotated[User, Depends(require_roles("admin", "support_agent"))],
    service: Annotated[SupportService, Depends(get_support_service)],
    date_from: Annotated[datetime | None, Query()] = None,
    date_to: Annotated[datetime | None, Query()] = None,
) -> SupportTicketSummaryResponse:
    """Return database-backed ticket counts, distributions, and average resolution time."""
    return await service.get_admin_summary(date_from=date_from, date_to=date_to)


@admin_router.get("", response_model=SupportTicketListResponse)
async def list_admin_support_tickets(
    _staff: Annotated[User, Depends(require_roles("admin", "support_agent"))],
    service: Annotated[SupportService, Depends(get_support_service)],
    status_filter: Annotated[
        SupportTicketStatus | None, Query(alias="status")
    ] = None,
    priority: Annotated[SupportTicketPriority | None, Query()] = None,
    category: Annotated[str | None, Query(max_length=64)] = None,
    assigned_agent_id: Annotated[uuid.UUID | None, Query()] = None,
    search: Annotated[str | None, Query(max_length=200)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> SupportTicketListResponse:
    """List all support tickets for authorized admins and support agents."""
    items, total = await service.list_admin_tickets(
        status=status_filter,
        priority=priority,
        category=category,
        assigned_agent_id=assigned_agent_id,
        search=search,
        limit=limit,
        offset=offset,
    )
    return SupportTicketListResponse(
        items=[
            SupportTicketResponse.from_ticket(item, include_internal=True)
            for item in items
        ],
        total=total,
        limit=limit,
        offset=offset,
    )


@admin_router.get("/{ticket_ref}", response_model=SupportTicketAdminDetailResponse)
async def get_admin_support_ticket(
    ticket_ref: str,
    _staff: Annotated[User, Depends(require_roles("admin", "support_agent"))],
    service: Annotated[SupportService, Depends(get_support_service)],
) -> SupportTicketAdminDetailResponse:
    """Retrieve any support ticket by UUID or ticket number for staff."""
    ticket = await service.get_admin_ticket(ticket_ref)
    return SupportTicketAdminDetailResponse.from_admin_ticket(ticket)


@admin_router.patch("/{ticket_ref}", response_model=SupportTicketAdminDetailResponse)
async def update_admin_support_ticket(
    ticket_ref: str,
    payload: SupportTicketAdminUpdateRequest,
    staff_user: Annotated[User, Depends(require_roles("admin", "support_agent"))],
    service: Annotated[SupportService, Depends(get_support_service)],
) -> SupportTicketAdminDetailResponse:
    """Update status, priority, or assignment on a support ticket."""
    ticket = await service.update_admin_ticket(
        ticket_ref,
        payload,
        actor_id=staff_user.id,
    )
    return SupportTicketAdminDetailResponse.from_admin_ticket(ticket)


@admin_router.post("/{ticket_ref}/replies", response_model=SupportTicketResponse)
async def reply_as_support_staff(
    ticket_ref: str,
    payload: SupportTicketReplyRequest,
    staff_user: Annotated[User, Depends(require_roles("admin", "support_agent"))],
    service: Annotated[SupportService, Depends(get_support_service)],
) -> SupportTicketResponse:
    """Post a support staff reply on a ticket (preserved compatibility endpoint)."""
    ticket = await service.add_staff_message(
        staff_user.id,
        ticket_ref,
        payload.message,
        is_internal=False,
        sender_roles=staff_user.role_names,
    )
    return SupportTicketResponse.from_ticket(ticket, include_internal=True)


@admin_router.post(
    "/{ticket_ref}/messages",
    response_model=SupportTicketAdminDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Post a customer-visible staff reply or internal staff note",
)
async def create_admin_ticket_message(
    ticket_ref: str,
    payload: SupportTicketMessageCreateRequest,
    staff_user: Annotated[User, Depends(require_roles("admin", "support_agent"))],
    service: Annotated[SupportService, Depends(get_support_service)],
) -> SupportTicketAdminDetailResponse:
    """Post a staff reply (is_internal=false) or internal note (is_internal=true)."""
    ticket = await service.add_staff_message(
        staff_user.id,
        ticket_ref,
        payload.message,
        is_internal=payload.is_internal,
        sender_roles=staff_user.role_names,
    )
    return SupportTicketAdminDetailResponse.from_admin_ticket(ticket)


@admin_router.get(
    "/{ticket_ref}/messages",
    response_model=list[SupportTicketMessageResponse],
    status_code=status.HTTP_200_OK,
    summary="List full message history including internal notes for staff",
)
async def list_admin_ticket_messages(
    ticket_ref: str,
    _staff: Annotated[User, Depends(require_roles("admin", "support_agent"))],
    service: Annotated[SupportService, Depends(get_support_service)],
) -> list[SupportTicketMessageResponse]:
    """Return ordered message history including internal notes for staff."""
    ticket = await service.get_admin_ticket(ticket_ref)
    return [
        SupportTicketMessageResponse.model_validate(msg)
        for msg in getattr(ticket, "messages", [])
    ]


@admin_router.post(
    "/{ticket_ref}/escalate",
    response_model=SupportTicketEscalateResponse,
    status_code=status.HTTP_200_OK,
    summary="Escalate a support ticket with reason and audit trail",
    responses={
        404: {"description": "Support ticket not found"},
        409: {"description": "Ticket already escalated, resolved, or closed"},
    },
)
async def escalate_admin_support_ticket(
    ticket_ref: str,
    payload: SupportTicketEscalateRequest,
    staff_user: Annotated[User, Depends(require_roles("admin", "support_agent"))],
    service: Annotated[SupportService, Depends(get_support_service)],
) -> SupportTicketEscalateResponse:
    """Escalate a support ticket and persist escalation and audit records."""
    ticket, escalation = await service.escalate_admin_ticket(
        staff_id=staff_user.id,
        ticket_ref=ticket_ref,
        payload=payload,
    )
    return SupportTicketEscalateResponse(
        ticket=SupportTicketAdminDetailResponse.from_admin_ticket(ticket),
        escalation=SupportEscalationResponse.model_validate(escalation),
    )
