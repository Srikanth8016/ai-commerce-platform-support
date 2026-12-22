"""Business logic for customer support tickets, replies, notes, and escalations."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.core.logging import get_logger
from app.modules.support.models import (
    SupportEscalation,
    SupportTicket,
    SupportTicketAuditLog,
    SupportTicketMessage,
    SupportTicketPriority,
    SupportTicketStatus,
)
from app.modules.support.repository import SupportRepository
from app.modules.support.schemas import (
    SupportTicketAdminUpdateRequest,
    SupportTicketCreateRequest,
    SupportTicketEscalateRequest,
    SupportTicketSummaryResponse,
)

logger = get_logger(__name__)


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
                is_internal=False,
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
                is_internal=False,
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
                    ticket.escalated_at = datetime.now(UTC)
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
        priority: SupportTicketPriority | None = None,
        category: str | None = None,
        assigned_agent_id: uuid.UUID | None = None,
        search: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[SupportTicket], int]:
        """List all support tickets for authorized support staff."""
        return await self._repo.list_admin(
            status=status,
            priority=priority,
            category=category,
            assigned_agent_id=assigned_agent_id,
            search=search,
            limit=limit,
            offset=offset,
        )

    async def get_admin_summary(
        self,
        *,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ) -> SupportTicketSummaryResponse:
        """Return database-backed KPI metrics for support operations."""
        raw = await self._repo.get_admin_summary(
            date_from=date_from,
            date_to=date_to,
        )
        status_dist: dict[str, int] = raw["status_distribution"]
        priority_dist: dict[str, int] = raw["priority_distribution"]
        in_progress = status_dist.get(SupportTicketStatus.IN_PROGRESS.value, 0)
        waiting_customer = status_dist.get(
            SupportTicketStatus.WAITING_CUSTOMER.value, 0
        )
        return SupportTicketSummaryResponse(
            total_tickets=sum(status_dist.values()),
            open_tickets=status_dist.get(SupportTicketStatus.OPEN.value, 0),
            pending_tickets=in_progress + waiting_customer,
            in_progress_tickets=in_progress,
            waiting_customer_tickets=waiting_customer,
            resolved_tickets=status_dist.get(SupportTicketStatus.RESOLVED.value, 0),
            closed_tickets=status_dist.get(SupportTicketStatus.CLOSED.value, 0),
            escalated_tickets=status_dist.get(SupportTicketStatus.ESCALATED.value, 0),
            priority_distribution=priority_dist,
            status_distribution=status_dist,
            average_resolution_time_hours=raw["average_resolution_time_hours"],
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
        *,
        actor_id: uuid.UUID | None = None,
    ) -> SupportTicket:
        """Update ticket status, priority, or assigned agent with audit logging."""
        ticket = await self._lookup_ticket(ticket_ref, for_update=True)
        if ticket is None:
            raise NotFoundError("Support ticket not found.")

        now = datetime.now(UTC)
        prev_status = ticket.status

        if payload.status is not None and payload.status.value != ticket.status:
            ticket.status = payload.status.value
            if payload.status == SupportTicketStatus.RESOLVED and ticket.resolved_at is None:
                ticket.resolved_at = now
            elif payload.status == SupportTicketStatus.CLOSED and ticket.closed_at is None:
                ticket.closed_at = now
            elif payload.status == SupportTicketStatus.ESCALATED and ticket.escalated_at is None:
                ticket.escalated_at = now
            await self._repo.add_audit_log(
                SupportTicketAuditLog(
                    ticket_id=ticket.id,
                    action="status_changed",
                    previous_status=prev_status,
                    new_status=ticket.status,
                    actor_id=actor_id,
                )
            )

        if payload.priority is not None:
            ticket.priority = payload.priority.value
        if payload.assigned_agent_id is not None:
            ticket.assigned_agent_id = payload.assigned_agent_id

        await self._repo.save(ticket)
        await self._session.commit()
        loaded = await self._repo.get_by_id(ticket.id)
        return loaded if loaded is not None else ticket

    async def escalate_admin_ticket(
        self,
        *,
        staff_id: uuid.UUID,
        ticket_ref: uuid.UUID | str,
        payload: SupportTicketEscalateRequest,
    ) -> tuple[SupportTicket, SupportEscalation]:
        """Escalate a support ticket, persist escalation & audit record, and prevent duplicates."""
        cleaned_reason = payload.reason.strip()
        if len(cleaned_reason) < 3:
            raise BadRequestError("Escalation reason must be at least 3 characters.")

        ticket = await self._lookup_ticket(ticket_ref, for_update=True)
        if ticket is None:
            raise NotFoundError("Support ticket not found.")

        if ticket.status in {
            SupportTicketStatus.RESOLVED.value,
            SupportTicketStatus.CLOSED.value,
        }:
            raise ConflictError("Resolved or closed tickets cannot be escalated.")

        existing_escalation = await self._repo.get_open_escalation_for_ticket(ticket.id)
        if (
            ticket.status == SupportTicketStatus.ESCALATED.value
            or existing_escalation is not None
        ):
            raise ConflictError("Support ticket is already escalated.")

        now = datetime.now(UTC)
        prev_status = ticket.status
        ticket.status = SupportTicketStatus.ESCALATED.value
        ticket.escalated_at = now
        if payload.priority is not None:
            ticket.priority = payload.priority.value

        escalation = SupportEscalation(
            escalation_number=_generate_escalation_number(),
            conversation_id=f"ticket-{ticket.ticket_number}",
            user_id=ticket.user_id,
            ticket_id=ticket.id,
            escalated_by=staff_id,
            order_reference=ticket.order_reference,
            issue_category=(payload.issue_category or ticket.category).strip(),
            reason=cleaned_reason,
            status="open",
        )
        await self._repo.add_escalation(escalation)
        await self._repo.add_audit_log(
            SupportTicketAuditLog(
                ticket_id=ticket.id,
                action="escalated",
                previous_status=prev_status,
                new_status=SupportTicketStatus.ESCALATED.value,
                actor_id=staff_id,
                reason=cleaned_reason,
            )
        )
        await self._repo.save(ticket)
        await self._session.commit()

        logger.info(
            "support_ticket_escalated",
            ticket_id=str(ticket.id),
            escalation_number=escalation.escalation_number,
            actor_id=str(staff_id),
        )
        loaded = await self._repo.get_by_id(ticket.id)
        return (loaded if loaded is not None else ticket), escalation

    async def add_staff_message(
        self,
        staff_id: uuid.UUID,
        ticket_ref: uuid.UUID | str,
        message: str,
        *,
        is_internal: bool = False,
        sender_roles: list[str] | None = None,
    ) -> SupportTicket:
        """Append a staff reply or internal note to a support ticket."""
        cleaned = message.strip()
        if not cleaned:
            raise BadRequestError("Message cannot be empty.")

        ticket = await self._lookup_ticket(ticket_ref, for_update=True)
        if ticket is None:
            raise NotFoundError("Support ticket not found.")
        if ticket.status == SupportTicketStatus.CLOSED.value:
            raise ConflictError("Closed support tickets cannot receive messages.")

        role_label = (
            "admin"
            if sender_roles and "admin" in sender_roles
            else "support_agent"
        )
        await self._repo.add_message(
            SupportTicketMessage(
                ticket_id=ticket.id,
                sender_id=staff_id,
                sender_role=role_label,
                body=cleaned,
                is_internal=is_internal,
            )
        )

        prev_status = ticket.status
        if not is_internal and ticket.status == SupportTicketStatus.OPEN.value:
            ticket.status = SupportTicketStatus.IN_PROGRESS.value

        await self._repo.add_audit_log(
            SupportTicketAuditLog(
                ticket_id=ticket.id,
                action="internal_note_added" if is_internal else "staff_replied",
                previous_status=prev_status,
                new_status=ticket.status,
                actor_id=staff_id,
            )
        )
        await self._repo.save(ticket)
        await self._session.commit()

        logger.info(
            "support_ticket_staff_message_added",
            ticket_id=str(ticket.id),
            actor_id=str(staff_id),
            is_internal=is_internal,
        )
        loaded = await self._repo.get_by_id(ticket.id)
        return loaded if loaded is not None else ticket

    async def add_staff_reply(
        self,
        staff_id: uuid.UUID,
        ticket_ref: uuid.UUID | str,
        message: str,
    ) -> SupportTicket:
        """Backwards-compatible public staff reply helper."""
        return await self.add_staff_message(
            staff_id,
            ticket_ref,
            message,
            is_internal=False,
        )
