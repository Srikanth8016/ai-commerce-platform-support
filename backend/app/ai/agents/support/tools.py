"""Support ticket and escalation tool interfaces (no fake persistence)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Protocol

from pydantic import BaseModel, Field

from app.core.exceptions import ServiceUnavailableError


class SupportTicketRecord(BaseModel):
    """Verified support ticket record owned by an authenticated customer."""

    ticket_id: str
    user_id: uuid.UUID
    order_reference: str | None = None
    category: str
    subject: str
    description: str
    status: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class SupportEscalationRecord(BaseModel):
    """Verified escalation record persisted by an authorized backend service."""

    escalation_id: str
    conversation_id: str
    user_id: uuid.UUID
    reason: str
    issue_category: str
    ticket_id: str | None = None
    order_reference: str | None = None


class SupportToolsPort(Protocol):
    """Protocol for support ticket and escalation operations."""

    async def create_support_ticket(
        self,
        *,
        user_id: uuid.UUID,
        category: str,
        subject: str,
        description: str,
        order_reference: str | None = None,
        idempotency_key: str | None = None,
    ) -> SupportTicketRecord: ...

    async def get_support_ticket(
        self,
        *,
        ticket_id: str,
        user_id: uuid.UUID,
    ) -> SupportTicketRecord: ...

    async def get_customer_tickets(
        self,
        *,
        user_id: uuid.UUID,
        limit: int = 10,
    ) -> list[SupportTicketRecord]: ...

    async def add_customer_reply(
        self,
        *,
        ticket_id: str,
        user_id: uuid.UUID,
        message: str,
    ) -> SupportTicketRecord: ...

    async def create_escalation(
        self,
        *,
        conversation_id: str,
        user_id: uuid.UUID,
        reason: str,
        issue_category: str,
        ticket_id: str | None = None,
        order_reference: str | None = None,
    ) -> SupportEscalationRecord: ...


class UnavailableSupportTools:
    """Honest default adapter used until backend support ticket module is implemented."""

    async def create_support_ticket(self, **_kwargs: object) -> SupportTicketRecord:
        raise ServiceUnavailableError(
            "Support ticket service is not yet implemented on the backend."
        )

    async def get_support_ticket(self, **_kwargs: object) -> SupportTicketRecord:
        raise ServiceUnavailableError(
            "Support ticket service is not yet implemented on the backend."
        )

    async def get_customer_tickets(
        self, **_kwargs: object
    ) -> list[SupportTicketRecord]:
        raise ServiceUnavailableError(
            "Support ticket service is not yet implemented on the backend."
        )

    async def add_customer_reply(self, **_kwargs: object) -> SupportTicketRecord:
        raise ServiceUnavailableError(
            "Support ticket service is not yet implemented on the backend."
        )

    async def create_escalation(self, **_kwargs: object) -> SupportEscalationRecord:
        raise ServiceUnavailableError(
            "Support escalation service is not yet implemented on the backend."
        )
