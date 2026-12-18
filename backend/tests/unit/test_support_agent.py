"""Isolated unit tests for Phase 7.7 Support Agent."""

from __future__ import annotations

import uuid

from app.ai.agents.base import (
    SpecializedAgentHandlerRegistry,
    SpecializedAgentRequest,
)
from app.ai.agents.registry import AgentRegistry
from app.ai.agents.support import SupportAgent, register_support_agent
from app.ai.agents.support.taxonomy import SupportIssueCategory, SupportIssueClassifier
from app.ai.agents.support.tools import SupportEscalationRecord, SupportTicketRecord
from app.ai.graphs.supervisor_graph import SupervisorOrchestrator
from app.ai.routing.taxonomy import CustomerIntent
from app.core.exceptions import NotFoundError


class _FakeSupportTools:
    def __init__(self) -> None:
        self.tickets: dict[str, SupportTicketRecord] = {}
        self.idempotency: dict[str, SupportTicketRecord] = {}
        self.escalations: list[SupportEscalationRecord] = []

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
        if idempotency_key and idempotency_key in self.idempotency:
            return self.idempotency[idempotency_key]
        tid = f"TKT-{len(self.tickets) + 101}"
        rec = SupportTicketRecord(
            ticket_id=tid,
            user_id=user_id,
            order_reference=order_reference,
            category=category,
            subject=subject,
            description=description,
            status="open",
        )
        self.tickets[tid] = rec
        if idempotency_key:
            self.idempotency[idempotency_key] = rec
        return rec

    async def get_support_ticket(
        self,
        *,
        ticket_id: str,
        user_id: uuid.UUID,
    ) -> SupportTicketRecord:
        rec = self.tickets.get(ticket_id)
        if rec is None or rec.user_id != user_id:
            raise NotFoundError("Support ticket not found.")
        return rec

    async def get_customer_tickets(
        self,
        *,
        user_id: uuid.UUID,
        limit: int = 10,
    ) -> list[SupportTicketRecord]:
        return [t for t in self.tickets.values() if t.user_id == user_id][:limit]

    async def add_customer_reply(
        self,
        *,
        ticket_id: str,
        user_id: uuid.UUID,
        message: str,
    ) -> SupportTicketRecord:
        rec = await self.get_support_ticket(ticket_id=ticket_id, user_id=user_id)
        updated = rec.model_copy(
            update={"description": f"{rec.description}\n{message}", "status": "updated"}
        )
        self.tickets[ticket_id] = updated
        return updated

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
        esc = SupportEscalationRecord(
            escalation_id=f"ESC-{len(self.escalations) + 1}",
            conversation_id=conversation_id,
            user_id=user_id,
            reason=reason,
            issue_category=issue_category,
            ticket_id=ticket_id,
            order_reference=order_reference,
        )
        self.escalations.append(esc)
        return esc


async def test_support_issue_classification() -> None:
    clf = SupportIssueClassifier()
    assert (await clf.classify("My item arrived damaged")).category == (
        SupportIssueCategory.DAMAGED_PRODUCT
    )
    assert (await clf.classify("There is a missing item from my box")).category == (
        SupportIssueCategory.MISSING_ITEM
    )
    assert (await clf.classify("My payment was charged twice")).category == (
        SupportIssueCategory.PAYMENT_PROBLEM
    )
    assert (await clf.classify("My delivery is delayed")).category == (
        SupportIssueCategory.DELIVERY_PROBLEM
    )
    assert (await clf.classify("Cannot login to my account")).category == (
        SupportIssueCategory.ACCOUNT_PROBLEM
    )
    assert (await clf.classify("What is your store policy?")).category == (
        SupportIssueCategory.GENERAL_QUESTION
    )


async def test_support_ticket_creation_idempotency_and_ownership() -> None:
    uid = uuid.uuid4()
    other_uid = uuid.uuid4()
    tools = _FakeSupportTools()
    agent = SupportAgent(tools=tools)

    # 1. Create ticket for damaged product (plus escalation)
    req = SpecializedAgentRequest(
        execution_id="exec-same",
        correlation_id="c1",
        conversation_id="conv-1",
        user_id=str(uid),
        user_message="My order ORD-501 arrived damaged!",
        intent=CustomerIntent.DAMAGED_PRODUCT,
    )
    res1 = await agent.execute(req)
    assert "TKT-101" in res1.response_text
    assert res1.metadata["escalation_reference"] == "ESC-1"

    # Retrying with same execution_id reuses idempotent ticket
    res2 = await agent.execute(req)
    assert "TKT-101" in res2.response_text
    assert len(tools.tickets) == 1

    # 2. Ticket lookup & customer reply by owner
    res_reply = await agent.execute(
        SpecializedAgentRequest(
            execution_id="exec-2",
            correlation_id="c2",
            conversation_id="conv-1",
            user_id=str(uid),
            user_message="Please add a reply to ticket TKT-101",
            intent=CustomerIntent.GENERAL_QUESTION,
        )
    )
    assert "updated" in res_reply.response_text

    # 3. Different customer cannot view TKT-101
    res_other = await agent.execute(
        SpecializedAgentRequest(
            execution_id="exec-3",
            correlation_id="c3",
            conversation_id="conv-2",
            user_id=str(other_uid),
            user_message="Check ticket TKT-101",
            intent=CustomerIntent.GENERAL_QUESTION,
        )
    )
    assert "No matching support ticket" in res_other.response_text


async def test_support_escalation_unavailable_backend_and_handoff() -> None:
    uid = uuid.uuid4()
    tools = _FakeSupportTools()
    agent = SupportAgent(tools=tools)

    # Explicit human request -> escalate
    res_human = await agent.execute(
        SpecializedAgentRequest(
            execution_id="exec-4",
            correlation_id="c4",
            conversation_id="conv-3",
            user_id=str(uid),
            user_message="I want to talk to a human supervisor",
            intent=CustomerIntent.COMPLAINT,
        )
    )
    assert res_human.status == "escalate"
    assert "ESC-1" in res_human.response_text

    # Delivery problem with order reference -> handoff to order-agent
    res_handoff = await agent.execute(
        SpecializedAgentRequest(
            execution_id="exec-5",
            correlation_id="c5",
            conversation_id="conv-4",
            user_id=str(uid),
            user_message="My delivery for ORD-777 is late",
            intent=CustomerIntent.DELAYED_DELIVERY,
        )
    )
    assert res_handoff.status == "handoff"
    assert res_handoff.handoff_to == "order-agent"

    # Unavailable backend -> honest escalation without fake ticket IDs
    unavailable_agent = SupportAgent()
    res_unavail = await unavailable_agent.execute(
        SpecializedAgentRequest(
            execution_id="exec-6",
            correlation_id="c6",
            conversation_id="conv-5",
            user_id=str(uid),
            user_message="My item arrived damaged",
            intent=CustomerIntent.DAMAGED_PRODUCT,
        )
    )
    assert res_unavail.status == "escalate"
    assert res_unavail.error_category == "service_unavailable"

    # Supervisor integration
    reg = AgentRegistry()
    handlers = SpecializedAgentHandlerRegistry()
    register_support_agent(registry=reg, handlers=handlers, tools=tools)
    sup = SupervisorOrchestrator(registry=reg, handlers=handlers)
    sup_resp = await sup.run(
        conversation_id="conv-sup-sup",
        user_id=str(uid),
        user_message="How can I contact customer support?",
    )
    assert sup_resp.execution_status == "completed"
    assert sup_resp.selected_agent == "support-agent"
