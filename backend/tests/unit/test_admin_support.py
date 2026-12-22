"""Unit tests for Phase 9.1.1 Admin Support Operations (summary, escalate, messages)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import httpx
import pytest

from app.core.config import Settings
from app.main import create_app
from app.modules.auth.dependencies import get_current_user
from app.modules.support.models import (
    SupportEscalation,
    SupportTicketAuditLog,
    SupportTicketMessage,
    SupportTicketPriority,
    SupportTicketStatus,
)
from app.modules.support.router import get_support_service
from app.modules.support.service import SupportService
from app.modules.users.constants import PermissionName, RoleName


def _make_user(
    *,
    role: str,
    user_id: uuid.UUID | None = None,
) -> SimpleNamespace:
    now = datetime.now(UTC)
    return SimpleNamespace(
        id=user_id or uuid.uuid4(),
        email=f"{role}@example.com",
        first_name=role.title(),
        last_name="Tester",
        is_active=True,
        is_verified=True,
        role_names=[role],
        permission_names=[PermissionName.PROFILE_READ.value],
        created_at=now,
        updated_at=now,
    )


def _make_ticket(
    *,
    user_id: uuid.UUID,
    status: str = SupportTicketStatus.OPEN.value,
    priority: str = SupportTicketPriority.NORMAL.value,
) -> SimpleNamespace:
    now = datetime.now(UTC)
    tid = uuid.uuid4()
    return SimpleNamespace(
        id=tid,
        ticket_number=f"TKT-{tid.hex[:10].upper()}",
        user_id=user_id,
        assigned_agent_id=None,
        order_reference="ORD-1001",
        category="order_issue",
        subject="Package delayed",
        description="My order has not arrived yet.",
        status=status,
        priority=priority,
        idempotency_key=None,
        resolved_at=None,
        escalated_at=None,
        closed_at=None,
        created_at=now,
        updated_at=now,
        messages=[
            SimpleNamespace(
                id=uuid.uuid4(),
                ticket_id=tid,
                sender_id=user_id,
                sender_role="customer",
                body="My order has not arrived yet.",
                is_internal=False,
                created_at=now,
            )
        ],
        audit_logs=[],
    )


class _InMemorySupportRepo:
    def __init__(self, tickets: list[SimpleNamespace]) -> None:
        self.tickets = {t.id: t for t in tickets}
        self.escalations: list[SupportEscalation] = []
        self.audit_logs: list[SupportTicketAuditLog] = []

    async def add_ticket(self, ticket: Any) -> Any:
        self.tickets[ticket.id] = ticket
        return ticket

    async def add_message(self, msg: SupportTicketMessage) -> SupportTicketMessage:
        msg.id = uuid.uuid4()
        msg.created_at = datetime.now(UTC)
        ticket = self.tickets[msg.ticket_id]
        ticket.messages.append(msg)
        return msg

    async def add_escalation(self, esc: SupportEscalation) -> SupportEscalation:
        esc.id = uuid.uuid4()
        esc.created_at = datetime.now(UTC)
        self.escalations.append(esc)
        return esc

    async def add_audit_log(
        self, entry: SupportTicketAuditLog
    ) -> SupportTicketAuditLog:
        entry.id = uuid.uuid4()
        entry.created_at = datetime.now(UTC)
        self.audit_logs.append(entry)
        ticket = self.tickets.get(entry.ticket_id)
        if ticket is not None:
            ticket.audit_logs.append(entry)
        return entry

    async def get_by_id(
        self, ticket_id: uuid.UUID, *, for_update: bool = False
    ) -> SimpleNamespace | None:
        return self.tickets.get(ticket_id)

    async def get_by_number(
        self, ticket_number: str, *, for_update: bool = False
    ) -> SimpleNamespace | None:
        upper = ticket_number.upper()
        return next(
            (t for t in self.tickets.values() if t.ticket_number == upper),
            None,
        )

    async def get_open_escalation_for_ticket(
        self, ticket_id: uuid.UUID
    ) -> SupportEscalation | None:
        return next(
            (
                e
                for e in self.escalations
                if e.ticket_id == ticket_id and e.status == "open"
            ),
            None,
        )

    async def list_for_user(
        self,
        user_id: uuid.UUID,
        *,
        status: SupportTicketStatus | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[SimpleNamespace], int]:
        items = [t for t in self.tickets.values() if t.user_id == user_id]
        if status is not None:
            items = [t for t in items if t.status == status.value]
        return items[offset : offset + limit], len(items)

    async def list_admin(
        self, **kwargs: Any
    ) -> tuple[list[SimpleNamespace], int]:
        items = list(self.tickets.values())
        status = kwargs.get("status")
        if status is not None:
            items = [t for t in items if t.status == status.value]
        return items, len(items)

    async def get_admin_summary(
        self,
        *,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ) -> dict[str, Any]:
        status_dist = {s.value: 0 for s in SupportTicketStatus}
        priority_dist = {p.value: 0 for p in SupportTicketPriority}
        for t in self.tickets.values():
            if date_from and t.created_at < date_from:
                continue
            if date_to and t.created_at > date_to:
                continue
            status_dist[t.status] = status_dist.get(t.status, 0) + 1
            priority_dist[t.priority] = priority_dist.get(t.priority, 0) + 1
        return {
            "status_distribution": status_dist,
            "priority_distribution": priority_dist,
            "average_resolution_time_hours": 4.5,
        }

    async def save(self, ticket: Any) -> Any:
        ticket.updated_at = datetime.now(UTC)
        return ticket


def _build_support_service(
    tickets: list[SimpleNamespace],
) -> tuple[SupportService, _InMemorySupportRepo]:
    fake_session = AsyncMock()
    service = SupportService(fake_session)
    repo = _InMemorySupportRepo(tickets)
    service._repo = repo  # type: ignore[assignment]
    return service, repo


@pytest.mark.asyncio
async def test_admin_can_retrieve_summary_and_customer_cannot(
    test_settings: Settings,
) -> None:
    app = create_app(test_settings)
    admin = _make_user(role=RoleName.ADMIN.value)
    customer = _make_user(role=RoleName.CUSTOMER.value)
    t1 = _make_ticket(user_id=customer.id, status=SupportTicketStatus.OPEN.value)
    t2 = _make_ticket(
        user_id=customer.id,
        status=SupportTicketStatus.ESCALATED.value,
        priority=SupportTicketPriority.HIGH.value,
    )
    service, _repo = _build_support_service([t1, t2])
    app.dependency_overrides[get_support_service] = lambda: service

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        # Customer forbidden
        app.dependency_overrides[get_current_user] = lambda: customer
        forbidden = await client.get("/api/v1/admin/support/tickets/summary")
        assert forbidden.status_code == 403

        # Admin succeeds
        app.dependency_overrides[get_current_user] = lambda: admin
        res = await client.get("/api/v1/admin/support/tickets/summary")
        assert res.status_code == 200
        data = res.json()
        assert data["total_tickets"] == 2
        assert data["open_tickets"] == 1
        assert data["escalated_tickets"] == 1
        assert data["priority_distribution"]["high"] == 1
        assert data["average_resolution_time_hours"] == 4.5


@pytest.mark.asyncio
async def test_admin_escalation_and_duplicate_prevention(
    test_settings: Settings,
) -> None:
    app = create_app(test_settings)
    admin = _make_user(role=RoleName.ADMIN.value)
    customer = _make_user(role=RoleName.CUSTOMER.value)
    ticket = _make_ticket(user_id=customer.id)
    service, repo = _build_support_service([ticket])

    app.dependency_overrides[get_current_user] = lambda: admin
    app.dependency_overrides[get_support_service] = lambda: service

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        # Invalid ticket ID returns 404
        missing = await client.post(
            f"/api/v1/admin/support/tickets/{uuid.uuid4()}/escalate",
            json={"reason": "Customer requested supervisor"},
        )
        assert missing.status_code == 404

        # Valid escalation
        esc = await client.post(
            f"/api/v1/admin/support/tickets/{ticket.id}/escalate",
            json={"reason": "Carrier lost high-value parcel", "priority": "urgent"},
        )
        assert esc.status_code == 200
        body = esc.json()
        assert body["ticket"]["status"] == "escalated"
        assert body["ticket"]["priority"] == "urgent"
        assert body["escalation"]["escalated_by"] == str(admin.id)
        assert len(repo.escalations) == 1
        assert len(repo.audit_logs) == 1

        # Duplicate escalation blocked safely
        dup = await client.post(
            f"/api/v1/admin/support/tickets/{ticket.id}/escalate",
            json={"reason": "Duplicate attempt"},
        )
        assert dup.status_code == 409
        assert len(repo.escalations) == 1


@pytest.mark.asyncio
async def test_internal_notes_hidden_from_customers_and_replies_compat(
    test_settings: Settings,
) -> None:
    app = create_app(test_settings)
    agent = _make_user(role=RoleName.SUPPORT_AGENT.value)
    customer = _make_user(role=RoleName.CUSTOMER.value)
    ticket = _make_ticket(user_id=customer.id)
    service, _repo = _build_support_service([ticket])

    app.dependency_overrides[get_support_service] = lambda: service

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        # Staff posts an internal note via /messages
        app.dependency_overrides[get_current_user] = lambda: agent
        note_res = await client.post(
            f"/api/v1/admin/support/tickets/{ticket.id}/messages",
            json={"message": "INTERNAL: Check fraud score before refund", "is_internal": True},
        )
        assert note_res.status_code == 200
        assert any(m["is_internal"] is True for m in note_res.json()["messages"])

        # Staff posts a public reply via legacy /replies endpoint (backwards compat)
        reply_res = await client.post(
            f"/api/v1/admin/support/tickets/{ticket.id}/replies",
            json={"message": "We are checking with the carrier now."},
        )
        assert reply_res.status_code == 200
        assert reply_res.json()["status"] == "in_progress"

        # Staff can see all messages including internal note
        staff_msgs = await client.get(
            f"/api/v1/admin/support/tickets/{ticket.id}/messages"
        )
        assert staff_msgs.status_code == 200
        assert len(staff_msgs.json()) == 3

        # Customer MUST NEVER see internal notes on any customer-facing endpoint
        app.dependency_overrides[get_current_user] = lambda: customer
        cust_detail = await client.get(f"/api/v1/support/tickets/{ticket.id}")
        assert cust_detail.status_code == 200
        cust_bodies = [m["body"] for m in cust_detail.json()["messages"]]
        assert "INTERNAL: Check fraud score before refund" not in cust_bodies
        assert "We are checking with the carrier now." in cust_bodies

        cust_list = await client.get("/api/v1/support/tickets")
        assert cust_list.status_code == 200
        list_bodies = [m["body"] for m in cust_list.json()["items"][0]["messages"]]
        assert "INTERNAL: Check fraud score before refund" not in list_bodies

        cust_reply = await client.post(
            f"/api/v1/support/tickets/{ticket.id}/replies",
            json={"message": "Thank you for the update."},
        )
        assert cust_reply.status_code == 200
        reply_bodies = [m["body"] for m in cust_reply.json()["messages"]]
        assert "INTERNAL: Check fraud score before refund" not in reply_bodies
