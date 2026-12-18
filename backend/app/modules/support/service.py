"""Business logic for customer support tickets, replies, and escalations."""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.modules.support.models import (
    SupportEscalation,
    SupportTicket,
    SupportTicketMessage,
    SupportTicketStatus,
)
from app.modules.support.repository import SupportRepository
from app.modules.support.schemas import (
    SupportTicketAdminUpdateRequest,
    SupportTicketCreateRequest,
)


def _generate_ticket_number() -> str:
    return f"TKT-{uuid.uuid4().hex[:10].upper()}"


def _generate_escalation_number() -> str:
    return f"ESC-{uuid.uuid4().hex[:10].upper()}"


class SupportService:
    """Service layer for customer support tickets and human escalations."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repo = SupportRepository(session)

    async def _lookup_ticket(
        self, ticket_ref: uuid.UUID | str, *, for_update: bool = False
    ) -> SupportTicket | None:
        if isinstance(ticket_ref, uuid.UUID):
            return await self._repo.get_by_id(ticket_ref, for_update=for_update)
        try:
            parsed = uuid.UUID(str(ticket_ref))
            return await self._repo.get_by_id(parsed, for_update=for_update)
        except ValueError:
            return await self._repo.get_by_number(
                str(ticket_ref), for_update=for_update
            )

    async def create_customer_ticket(
        self,
        user_id: uuid.UUID,
        payload: SupportTicketCreateRequest,
    ) -> SupportTicket:
        """Create a support ticket idempotently and record the initial customer message."""
        if payload.idempotency_key:
            existing = await self._repo.get_by_idempotency_key(
                payload.idempotency_key
            )
            if existing is not None:
                if existing.user_id != user_id:
                    raise ConflictError("Idempotency key already in use.")
                return existing

        ticket = SupportTicket(
            ticket_number=_generate_ticket_number(),
            user_id=user_id,
            order_reference=payload.order_reference,
            category=payload.category.strip(),
            subject=payload.subject.strip(),
            description=payload.description.strip(),
            status=SupportTicketStatus.OPEN.value,
            priority=payload.priority.value,
            idempotency_key=payload.idempotency_key,
        )
        await self._repo.add_ticket(ticket)
        await self._repo.add_message(
            SupportTicketMessage(
                ticket_id=ticket.id,
                sender_id=user_id,
                sender_role="customer",
                body=payload.description.strip(),
            )
        )
        await self._session.commit()
        loaded = await self._repo.get_by_id(ticket.id)
        return loaded if loaded is not None else ticket

    async def list_customer_tickets(
        self,
        user_id: uuid.UUID,
        *,
        status: SupportTicketStatus | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[SupportTicket], int]:
        """List support tickets owned by the authenticated customer."""
        return await self._repo.list_for_user(
            user_id, status=status, limit=limit, offset=offset
        )

    async def get_customer_ticket(
        self,
        user_id: uuid.UUID,
        ticket_ref: uuid.UUID | str,
    ) -> SupportTicket:
        """Retrieve a customer's support ticket by UUID or ticket number."""
        ticket = await self._lookup_ticket(ticket_ref)
        if ticket is None or ticket.user_id != user_id:
            raise NotFoundError("Support ticket not found.")
        return ticket

    async def add_customer_reply(
        self,
        user_id: uuid.UUID,
        ticket_ref: uuid.UUID | str,
        message: str,
    ) -> SupportTicket:
        """Append a customer reply to an open or active support ticket."""
        cleaned = message.strip()
        if not cleaned:
            raise BadRequestError("Reply message cannot be empty.")

        ticket = await self._lookup_ticket(ticket_ref, for_update=True)
        if ticket is None or ticket.user_id != user_id:
            raise NotFoundError("Support ticket not found.")
        if ticket.status == SupportTicketStatus.CLOSED.value:
            raise ConflictError("Closed support tickets cannot receive replies.")

        await self._repo.add_message(
            SupportTicketMessage(
                ticket_id=ticket.id,
                sender_id=user_id,
                sender_role="customer",
                body=cleaned,
            )
        )
        if ticket.status in {
            SupportTicketStatus.WAITING_CUSTOMER.value,
            SupportTicketStatus.RESOLVED.value,
        }:
            ticket.status = SupportTicketStatus.OPEN.value
        await self._repo.save(ticket)
        await self._session.commit()
        loaded = await self._repo.get_by_id(ticket.id)
        return loaded if loaded is not None else ticket

    async def create_escalation(
        self,
        *,
        conversation_id: str,
        user_id: uuid.UUID,
        reason: str,
        issue_category: str,
        ticket_ref: str | None = None,
        order_reference: str | None = None,
    ) -> SupportEscalation:
        """Create a human support escalation linked to an optional ticket."""
        linked_ticket_id: uuid.UUID | None = None
        if ticket_ref:
            ticket = await self._lookup_ticket(ticket_ref, for_update=True)
            if ticket is not None and ticket.user_id == user_id:
                linked_ticket_id = ticket.id
                if ticket.status not in {
                    SupportTicketStatus.RESOLVED.value,
                    SupportTicketStatus.CLOSED.value,
                }:
                    ticket.status = SupportTicketStatus.ESCALATED.value
                    await self._repo.save(ticket)

        escalation = SupportEscalation(
            escalation_number=_generate_escalation_number(),
            conversation_id=conversation_id,
            user_id=user_id,
            ticket_id=linked_ticket_id,
            order_reference=order_reference,
            issue_category=issue_category,
            reason=reason.strip(),
            status="open",
        )
        await self._repo.add_escalation(escalation)
        await self._session.commit()
        return escalation

    async def list_admin_tickets(
        self,
        *,
        status: SupportTicketStatus | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[SupportTicket], int]:
        """List all support tickets for authorized support staff."""
        return await self._repo.list_admin(
            status=status, limit=limit, offset=offset
        )

    async def get_admin_ticket(
        self, ticket_ref: uuid.UUID | str
    ) -> SupportTicket:
        """Retrieve any support ticket by UUID or ticket number for staff."""
        ticket = await self._lookup_ticket(ticket_ref)
        if ticket is None:
            raise NotFoundError("Support ticket not found.")
        return ticket

    async def update_admin_ticket(
        self,
        ticket_ref: uuid.UUID | str,
        payload: SupportTicketAdminUpdateRequest,
    ) -> SupportTicket:
        """Update ticket status, priority, or assigned agent."""
        ticket = await self._lookup_ticket(ticket_ref, for_update=True)
        if ticket is None:
            raise NotFoundError("Support ticket not found.")
        if payload.status is not None:
            ticket.status = payload.status.value
        if payload.priority is not None:
            ticket.priority = payload.priority.value
        if payload.assigned_agent_id is not None:
            ticket.assigned_agent_id = payload.assigned_agent_id
        await self._repo.save(ticket)
        await self._session.commit()
        loaded = await self._repo.get_by_id(ticket.id)
        return loaded if loaded is not None else ticket

    async def add_staff_reply(
        self,
        staff_id: uuid.UUID,
        ticket_ref: uuid.UUID | str,
        message: str,
    ) -> SupportTicket:
        """Append a staff/support-agent reply to a ticket."""
        cleaned = message.strip()
        if not cleaned:
            raise BadRequestError("Reply message cannot be empty.")

        ticket = await self._lookup_ticket(ticket_ref, for_update=True)
        if ticket is None:
            raise NotFoundError("Support ticket not found.")
        if ticket.status == SupportTicketStatus.CLOSED.value:
            raise ConflictError("Closed support tickets cannot receive replies.")

        await self._repo.add_message(
            SupportTicketMessage(
                ticket_id=ticket.id,
                sender_id=staff_id,
                sender_role="support_agent",
                body=cleaned,
            )
        )
        if ticket.status == SupportTicketStatus.OPEN.value:
            ticket.status = SupportTicketStatus.IN_PROGRESS.value
        await self._repo.save(ticket)
        await self._session.commit()
        loaded = await self._repo.get_by_id(ticket.id)
        return loaded if loaded is not None else ticket
