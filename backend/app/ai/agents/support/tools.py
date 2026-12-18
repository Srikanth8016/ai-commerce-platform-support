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


class BackendSupportTools:
    """Production adapter delegating support operations to SupportService."""

    def __init__(self, support_service: object) -> None:
        from app.modules.support.service import SupportService

        if not isinstance(support_service, SupportService):
            raise TypeError("support_service must be a SupportService instance.")
        self._service = support_service

    @staticmethod
    def _to_ticket_record(ticket: object) -> SupportTicketRecord:
        from app.modules.support.models import SupportTicket

        assert isinstance(ticket, SupportTicket)
        return SupportTicketRecord(
            ticket_id=ticket.ticket_number,
            user_id=ticket.user_id,
            order_reference=ticket.order_reference,
            category=ticket.category,
            subject=ticket.subject,
            description=ticket.description,
            status=ticket.status,
            created_at=ticket.created_at,
            updated_at=ticket.updated_at,
        )

    async def create_support_ticket(
        self,
        *,
        user_id: uuid.UUID,
        category: str,
        subject: str,
        description: str,
        order_reference: str | None = None,
        idempotency_key: str | None = None,
    ) -> SupportTicketRecord:
        from app.modules.support.schemas import SupportTicketCreateRequest

        ticket = await self._service.create_customer_ticket(
            user_id,
            SupportTicketCreateRequest(
                category=category,
                subject=subject,
                description=description,
                order_reference=order_reference,
                idempotency_key=idempotency_key,
            ),
        )
        return self._to_ticket_record(ticket)

    async def get_support_ticket(
        self,
        *,
        ticket_id: str,
        user_id: uuid.UUID,
    ) -> SupportTicketRecord:
        ticket = await self._service.get_customer_ticket(user_id, ticket_id)
        return self._to_ticket_record(ticket)

    async def get_customer_tickets(
        self,
        *,
        user_id: uuid.UUID,
        limit: int = 10,
    ) -> list[SupportTicketRecord]:
        items, _ = await self._service.list_customer_tickets(user_id, limit=limit)
        return [self._to_ticket_record(item) for item in items]

    async def add_customer_reply(
        self,
        *,
        ticket_id: str,
        user_id: uuid.UUID,
        message: str,
    ) -> SupportTicketRecord:
        ticket = await self._service.add_customer_reply(user_id, ticket_id, message)
        return self._to_ticket_record(ticket)

    async def create_escalation(
        self,
        *,
        conversation_id: str,
        user_id: uuid.UUID,
        reason: str,
        issue_category: str,
        ticket_id: str | None = None,
        order_reference: str | None = None,
    ) -> SupportEscalationRecord:
        esc = await self._service.create_escalation(
            conversation_id=conversation_id,
            user_id=user_id,
            reason=reason,
            issue_category=issue_category,
            ticket_ref=ticket_id,
            order_reference=order_reference,
        )
        return SupportEscalationRecord(
            escalation_id=esc.escalation_number,
            conversation_id=esc.conversation_id,
            user_id=esc.user_id,
            reason=esc.reason,
            issue_category=esc.issue_category,
            ticket_id=ticket_id,
            order_reference=esc.order_reference,
        )
