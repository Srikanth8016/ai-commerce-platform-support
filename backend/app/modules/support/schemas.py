"""Pydantic v2 schemas for customer and admin support ticket endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.support.models import SupportTicketPriority, SupportTicketStatus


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
    created_at: datetime
    updated_at: datetime
    messages: list[SupportTicketMessageResponse] = Field(default_factory=list)


class SupportTicketListResponse(BaseModel):
    """Paginated support ticket list."""

    items: list[SupportTicketResponse]
    total: int
    limit: int
    offset: int


class SupportEscalationResponse(BaseModel):
    """Serialized support escalation record."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    escalation_number: str
    conversation_id: str
    user_id: uuid.UUID
    ticket_id: uuid.UUID | None
    order_reference: str | None
    issue_category: str
    reason: str
    status: str
    created_at: datetime
