"""Pydantic v2 schemas for customer and admin support ticket endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.support.models import (
    SupportTicket,
    SupportTicketPriority,
    SupportTicketStatus,
)


class SupportTicketCreateRequest(BaseModel):
    """Customer request to open a new support ticket."""

    category: str = Field(min_length=2, max_length=64)
    subject: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=5, max_length=4000)
    order_reference: str | None = Field(default=None, max_length=64)
    priority: SupportTicketPriority = SupportTicketPriority.NORMAL
    idempotency_key: str | None = Field(default=None, max_length=128)


class SupportTicketReplyRequest(BaseModel):
    """Customer or staff reply on an existing support ticket."""

    message: str = Field(min_length=1, max_length=4000)


class SupportTicketMessageCreateRequest(BaseModel):
    """Staff reply or internal note payload for /messages endpoint."""

    message: str = Field(min_length=1, max_length=4000)
    is_internal: bool = Field(default=False)


class SupportTicketEscalateRequest(BaseModel):
    """Admin/staff request to escalate a support ticket."""

    reason: str = Field(min_length=3, max_length=2000)
    issue_category: str | None = Field(default=None, max_length=64)
    priority: SupportTicketPriority | None = None


class SupportTicketAdminUpdateRequest(BaseModel):
    """Staff update for ticket status, priority, or assignee."""

    status: SupportTicketStatus | None = None
    priority: SupportTicketPriority | None = None
    assigned_agent_id: uuid.UUID | None = None


class SupportTicketMessageResponse(BaseModel):
    """Serialized support ticket message."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    ticket_id: uuid.UUID
    sender_id: uuid.UUID | None
    sender_role: str
    body: str
    is_internal: bool = False
    created_at: datetime


class SupportTicketAuditLogResponse(BaseModel):
    """Serialized support ticket audit log entry."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    ticket_id: uuid.UUID
    action: str
    previous_status: str | None
    new_status: str | None
    actor_id: uuid.UUID | None
    reason: str | None
    created_at: datetime


class SupportTicketResponse(BaseModel):
    """Serialized support ticket with messages."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    ticket_number: str
    user_id: uuid.UUID
    assigned_agent_id: uuid.UUID | None
    order_reference: str | None
    category: str
    subject: str
    description: str
    status: SupportTicketStatus
    priority: SupportTicketPriority
    resolved_at: datetime | None = None
    escalated_at: datetime | None = None
    closed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    messages: list[SupportTicketMessageResponse] = Field(default_factory=list)

    @classmethod
    def from_ticket(
        cls,
        ticket: SupportTicket,
        *,
        include_internal: bool = False,
    ) -> SupportTicketResponse:
        """Serialize a SupportTicket while enforcing internal-note visibility rules."""
        raw_messages = getattr(ticket, "messages", []) or []
        visible_messages = [
            SupportTicketMessageResponse.model_validate(msg)
            for msg in raw_messages
            if include_internal or not getattr(msg, "is_internal", False)
        ]
        return cls(
            id=ticket.id,
            ticket_number=ticket.ticket_number,
            user_id=ticket.user_id,
            assigned_agent_id=ticket.assigned_agent_id,
            order_reference=ticket.order_reference,
            category=ticket.category,
            subject=ticket.subject,
            description=ticket.description,
            status=SupportTicketStatus(ticket.status),
            priority=SupportTicketPriority(ticket.priority),
            resolved_at=getattr(ticket, "resolved_at", None),
            escalated_at=getattr(ticket, "escalated_at", None),
            closed_at=getattr(ticket, "closed_at", None),
            created_at=ticket.created_at,
            updated_at=ticket.updated_at,
            messages=visible_messages,
        )


class SupportTicketAdminDetailResponse(SupportTicketResponse):
    """Staff-facing ticket detail including internal notes and audit history."""

    audit_logs: list[SupportTicketAuditLogResponse] = Field(default_factory=list)

    @classmethod
    def from_admin_ticket(cls, ticket: SupportTicket) -> SupportTicketAdminDetailResponse:
        """Serialize a SupportTicket with internal notes and audit logs for staff."""
        base = SupportTicketResponse.from_ticket(ticket, include_internal=True)
        raw_audits = getattr(ticket, "audit_logs", []) or []
        return cls(
            **base.model_dump(),
            audit_logs=[
                SupportTicketAuditLogResponse.model_validate(entry)
                for entry in raw_audits
            ],
        )


class SupportTicketListResponse(BaseModel):
    """Paginated support ticket list."""

    items: list[SupportTicketResponse]
    total: int
    limit: int
    offset: int


class SupportTicketSummaryResponse(BaseModel):
    """Database-backed KPI summary for admin support operations."""

    total_tickets: int = 0
    open_tickets: int = 0
    pending_tickets: int = 0
    in_progress_tickets: int = 0
    waiting_customer_tickets: int = 0
    resolved_tickets: int = 0
    closed_tickets: int = 0
    escalated_tickets: int = 0
    priority_distribution: dict[str, int] = Field(default_factory=dict)
    status_distribution: dict[str, int] = Field(default_factory=dict)
    average_resolution_time_hours: float | None = None


class SupportEscalationResponse(BaseModel):
    """Serialized support escalation record."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    escalation_number: str
    conversation_id: str
    user_id: uuid.UUID
    ticket_id: uuid.UUID | None
    escalated_by: uuid.UUID | None = None
    order_reference: str | None
    issue_category: str
    reason: str
    status: str
    created_at: datetime


class SupportTicketEscalateResponse(BaseModel):
    """Response returned after escalating a support ticket."""

    ticket: SupportTicketAdminDetailResponse
    escalation: SupportEscalationResponse
