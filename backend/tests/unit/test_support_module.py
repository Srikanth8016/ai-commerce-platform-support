"""Unit and FastAPI integration tests for the Support Tickets module."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from app.ai.agents.support.tools import BackendSupportTools
from app.core.database import get_db_session
from app.core.exceptions import ConflictError, NotFoundError
from app.main import create_app
from app.modules.auth.dependencies import require_authenticated_user
from app.modules.support.models import (
    SupportEscalation,
    SupportTicket,
    SupportTicketMessage,
    SupportTicketPriority,
    SupportTicketStatus,
)
from app.modules.support.schemas import (
    SupportTicketAdminUpdateRequest,
    SupportTicketCreateRequest,
)
from app.modules.support.service import SupportService


class _InMemorySupportRepo:
    def __init__(self) -> None:
        self.tickets: dict[uuid.UUID, SupportTicket] = {}
        self.escalations: dict[uuid.UUID, SupportEscalation] = {}

    async def add_ticket(self, ticket: SupportTicket) -> SupportTicket:
        now = datetime.now(UTC)
        ticket.id = ticket.id or uuid.uuid4()
        ticket.created_at = ticket.created_at or now
        ticket.updated_at = ticket.updated_at or now
        ticket.messages = list(ticket.messages or [])
        self.tickets[ticket.id] = ticket
        return ticket

    async def add_message(self, msg: SupportTicketMessage) -> SupportTicketMessage:
        now = datetime.now(UTC)
        msg.id = msg.id or uuid.uuid4()
        msg.created_at = msg.created_at or now
        msg.updated_at = msg.updated_at or now
        ticket = self.tickets[msg.ticket_id]
        ticket.messages.append(msg)
        return msg

    async def add_escalation(self, esc: SupportEscalation) -> SupportEscalation:
        now = datetime.now(UTC)
        esc.id = esc.id or uuid.uuid4()
        esc.created_at = esc.created_at or now
        esc.updated_at = esc.updated_at or now
        self.escalations[esc.id] = esc
        return esc

    async def get_by_id(
        self, ticket_id: uuid.UUID, *, for_update: bool = False
    ) -> SupportTicket | None:
        _ = for_update
        return self.tickets.get(ticket_id)

    async def get_by_number(
        self, ticket_number: str, *, for_update: bool = False
    ) -> SupportTicket | None:
        _ = for_update
        for ticket in self.tickets.values():
            if ticket.ticket_number == ticket_number.upper():
                return ticket
        return None

    async def get_by_idempotency_key(
        self, idempotency_key: str
    ) -> SupportTicket | None:
        for ticket in self.tickets.values():
            if ticket.idempotency_key == idempotency_key:
                return ticket
        return None

    async def list_for_user(
        self,
        user_id: uuid.UUID,
        *,
        status: SupportTicketStatus | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[SupportTicket], int]:
        rows = [
            t
            for t in self.tickets.values()
            if t.user_id == user_id
            and (status is None or t.status == status.value)
        ]
        return rows[offset : offset + limit], len(rows)

    async def list_admin(
        self,
        *,
        status: SupportTicketStatus | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[SupportTicket], int]:
        rows = [
            t
            for t in self.tickets.values()
            if status is None or t.status == status.value
        ]
        return rows[offset : offset + limit], len(rows)

    async def save(self, ticket: SupportTicket) -> SupportTicket:
        ticket.updated_at = datetime.now(UTC)
        self.tickets[ticket.id] = ticket
        return ticket


@pytest.mark.asyncio
async def test_support_service_crud_idempotency_and_idor() -> None:
    session = AsyncMock()
    service = SupportService(session)
    repo = _InMemorySupportRepo()
    service._repo = repo  # type: ignore[assignment]

    owner_id = uuid.uuid4()
    other_id = uuid.uuid4()

    created = await service.create_customer_ticket(
        owner_id,
        SupportTicketCreateRequest(
            category="order_issue",
            subject="Damaged package on arrival",
            description="The outer box was crushed and the item has a dent.",
            order_reference="ORD-2026-1001",
            priority=SupportTicketPriority.HIGH,
            idempotency_key="idem-ticket-1",
        ),
    )
    assert created.ticket_number.startswith("TKT-")
    assert created.status == SupportTicketStatus.OPEN.value
    assert len(created.messages) == 1
    assert created.messages[0].sender_role == "customer"

    # Idempotent replay returns the exact same ticket
    replayed = await service.create_customer_ticket(
        owner_id,
        SupportTicketCreateRequest(
            category="order_issue",
            subject="Damaged package on arrival",
            description="The outer box was crushed and the item has a dent.",
            idempotency_key="idem-ticket-1",
        ),
    )
    assert replayed.id == created.id

    # Cross-user access is blocked
    with pytest.raises(NotFoundError):
        await service.get_customer_ticket(other_id, created.ticket_number)

    with pytest.raises(NotFoundError):
        await service.add_customer_reply(
            other_id, created.ticket_number, "Trying to hijack"
        )

    # Customer reply & staff update
    replied = await service.add_customer_reply(
        owner_id, created.ticket_number, "Attached photos in email."
    )
    assert len(replied.messages) == 2

    closed = await service.update_admin_ticket(
        created.ticket_number,
        SupportTicketAdminUpdateRequest(status=SupportTicketStatus.CLOSED),
    )
    assert closed.status == SupportTicketStatus.CLOSED.value

    with pytest.raises(ConflictError):
        await service.add_customer_reply(
            owner_id, created.ticket_number, "One more thing"
        )


@pytest.mark.asyncio
async def test_backend_support_tools_adapter() -> None:
    session = AsyncMock()
    service = SupportService(session)
    repo = _InMemorySupportRepo()
    service._repo = repo  # type: ignore[assignment]

    tools = BackendSupportTools(service)
    user_id = uuid.uuid4()

    rec = await tools.create_support_ticket(
        user_id=user_id,
        category="delivery",
        subject="Late courier delivery",
        description="My parcel has been stuck in transit for 5 days.",
        order_reference="ORD-9001",
    )
    assert rec.ticket_id.startswith("TKT-")
    assert rec.order_reference == "ORD-9001"

    fetched = await tools.get_support_ticket(
        ticket_id=rec.ticket_id, user_id=user_id
    )
    assert fetched.ticket_id == rec.ticket_id

    listed = await tools.get_customer_tickets(user_id=user_id)
    assert len(listed) == 1

    esc = await tools.create_escalation(
        conversation_id="conv-123",
        user_id=user_id,
        reason="Customer requested supervisor review",
        issue_category="delivery",
        ticket_id=rec.ticket_id,
        order_reference="ORD-9001",
    )
    assert esc.escalation_id.startswith("ESC-")
    updated = await tools.get_support_ticket(
        ticket_id=rec.ticket_id, user_id=user_id
    )
    assert updated.status == SupportTicketStatus.ESCALATED.value


def test_support_routes_registered_and_rbac_enforced() -> None:
    app = create_app()
    paths = set(app.openapi()["paths"].keys())
    assert "/api/v1/support/tickets" in paths
    assert "/api/v1/support/tickets/{ticket_ref}" in paths
    assert "/api/v1/support/tickets/{ticket_ref}/replies" in paths
    assert "/api/v1/admin/support/tickets" in paths

    customer_user = SimpleNamespace(
        id=uuid.uuid4(),
        email="customer@example.com",
        is_active=True,
        roles=["customer"],
        role_names=["customer"],
        permissions=[],
    )

    async def _fake_session():
        yield AsyncMock()

    app.dependency_overrides[get_db_session] = _fake_session
    app.dependency_overrides[require_authenticated_user] = lambda: customer_user

    client = TestClient(app)
    resp = client.get("/api/v1/admin/support/tickets")
    assert resp.status_code == 403
