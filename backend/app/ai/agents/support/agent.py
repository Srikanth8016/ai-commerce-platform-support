"""Support Agent implementing complaint triage, ticket tools, and escalation."""

from __future__ import annotations

import importlib.util
import re
import time
import uuid
from typing import Any

from app.ai.agents.base import (
    SpecializedAgentRequest,
    SpecializedAgentResult,
)
from app.ai.agents.support.state import SupportAgentState
from app.ai.agents.support.taxonomy import (
    SupportIssueCategory,
    SupportIssueClassifier,
)
from app.ai.agents.support.tools import (
    SupportToolsPort,
    UnavailableSupportTools,
)
from app.ai.rag.grounding import GroundedAnswerRequest, GroundedAnswerService
from app.ai.rag.models import KnowledgeAccessScope
from app.ai.rag.retrieval import RagRetrievalService
from app.ai.rag.retrieval_schemas import RetrievalFilter
from app.ai.routing.entities import EntityExtractorService
from app.core.exceptions import NotFoundError, ServiceUnavailableError
from app.core.logging import get_logger

logger = get_logger("app.ai.support")

_TICKET_ID_RE = re.compile(r"\b(TKT-[A-Za-z0-9\-]{2,32})\b", re.IGNORECASE)
_HUMAN_REQ_RE = re.compile(
    r"\b(human|representative|real\s+person|supervisor|agent\s+please|talk\s+to\s+someone)\b",
    re.IGNORECASE,
)


class SupportAgent:
    """Specialized agent for support questions, complaints, tickets, and escalations."""

    agent_id: str = "support-agent"
    required_permissions: tuple[str, ...] = ()

    def __init__(
        self,
        *,
        tools: SupportToolsPort | None = None,
        classifier: SupportIssueClassifier | None = None,
        entity_extractor: EntityExtractorService | None = None,
        retrieval_service: RagRetrievalService | None = None,
        grounded_service: GroundedAnswerService | None = None,
    ) -> None:
        self._tools: SupportToolsPort = tools or UnavailableSupportTools()
        self._classifier = classifier or SupportIssueClassifier()
        self._entities = entity_extractor or EntityExtractorService()
        self._retrieval = retrieval_service
        self._grounded = grounded_service

    async def node_understand_and_route(
        self, state: SupportAgentState
    ) -> SupportAgentState:
        """Verify customer identity, classify issue, and determine support action."""
        try:
            customer_uuid = uuid.UUID(str(state.get("user_id", "")))
        except ValueError:
            return {
                **state,
                "execution_status": "escalated",
                "escalation_required": True,
                "error_category": "unauthorized",
                "error_message": "Valid authenticated customer identity is required.",
                "final_response": "Authentication is required for support assistance.",
            }

        msg = state["customer_message"]
        classification = await self._classifier.classify(
            msg,
            correlation_id=state.get("correlation_id"),
        )
        entities = self._entities.extract(msg)
        ticket_match = _TICKET_ID_RE.search(msg)
        ticket_ref = ticket_match.group(1).upper() if ticket_match else None
        order_ref = entities.order_number or state.get("order_reference")

        # 1. Explicit human request -> escalate immediately
        if _HUMAN_REQ_RE.search(msg):
            return {
                **state,
                "verified_customer_id": str(customer_uuid),
                "issue_category": classification.category.value,
                "issue_summary": classification.summary,
                "order_reference": order_ref,
                "ticket_reference": ticket_ref,
                "action_type": "escalate",
                "escalation_required": True,
                "escalation_reason": "Customer explicitly requested human support.",
                "execution_status": "running",
            }

        # 2. Existing ticket inquiry or reply
        if ticket_ref or "ticket" in msg.lower():
            if not ticket_ref and "status" in msg.lower():
                return {
                    **state,
                    "verified_customer_id": str(customer_uuid),
                    "issue_category": classification.category.value,
                    "issue_summary": classification.summary,
                    "action_type": "list_tickets",
                    "execution_status": "running",
                }
            return {
                **state,
                "verified_customer_id": str(customer_uuid),
                "issue_category": classification.category.value,
                "issue_summary": classification.summary,
                "ticket_reference": ticket_ref,
                "order_reference": order_ref,
                "action_type": "ticket_lookup_or_reply" if ticket_ref else "create_ticket",
                "execution_status": "running",
            }

        # 3. Domain handoffs for delivery/refund/return when specialized
        if classification.category == SupportIssueCategory.DELIVERY_PROBLEM and order_ref:
            return {
                **state,
                "verified_customer_id": str(customer_uuid),
                "issue_category": classification.category.value,
                "issue_summary": classification.summary,
                "order_reference": order_ref,
                "action_type": "handoff",
                "handoff_to": "order-agent",
                "handoff_reason": "Delivery inquiry requires verified order & shipment lookup.",
                "execution_status": "running",
            }

        # 4. Complaint requiring ticket creation or clarification
        if classification.category in {
            SupportIssueCategory.DAMAGED_PRODUCT,
            SupportIssueCategory.MISSING_ITEM,
            SupportIssueCategory.INCORRECT_ITEM,
            SupportIssueCategory.PAYMENT_PROBLEM,
        }:
            return {
                **state,
                "verified_customer_id": str(customer_uuid),
                "issue_category": classification.category.value,
                "issue_summary": classification.summary,
                "order_reference": order_ref,
                "action_type": "create_ticket",
                "escalation_required": classification.escalation_recommended,
                "escalation_reason": classification.summary,
                "execution_status": "running",
            }

        # 5. General question / policy guidance
        if self._retrieval is not None and self._grounded is not None:
            ret_res = await self._retrieval.retrieve(
                query=msg,
                filters=RetrievalFilter(
                    access_scope=KnowledgeAccessScope.PUBLIC,
                    published_only=True,
                ),
                strategy="hybrid",
                top_k=4,
            )
            g_res = await self._grounded.generate_grounded_answer(
                GroundedAnswerRequest(
                    execution_id=state.get("execution_id", "exec-sup"),
                    conversation_id=state.get("conversation_id", "conv-sup"),
                    agent_name=self.agent_id,
                    question=msg,
                    retrieval_response=ret_res,
                    require_rag_evidence=True,
                )
            )
            if g_res.escalation_required:
                return {
                    **state,
                    "verified_customer_id": str(customer_uuid),
                    "issue_category": classification.category.value,
                    "execution_status": "escalated",
                    "escalation_required": True,
                    "escalation_reason": g_res.escalation_reason,
                    "error_category": g_res.error_category,
                    "final_response": g_res.answer_text,
                }
            return {
                **state,
                "verified_customer_id": str(customer_uuid),
                "issue_category": classification.category.value,
                "issue_summary": classification.summary,
                "action_type": "general_guidance",
                "execution_status": "completed",
                "final_response": g_res.answer_text,
            }

        return {
            **state,
            "verified_customer_id": str(customer_uuid),
            "issue_category": classification.category.value,
            "issue_summary": classification.summary,
            "action_type": "general_guidance",
            "execution_status": "completed",
            "final_response": (
                "I understand your question regarding "
                f"{classification.category.value.replace('_', ' ')}. "
                f"{classification.recommended_next_step}"
            ),
        }

    @staticmethod
    def route_after_understand(state: SupportAgentState) -> str:
        if state.get("execution_status") == "escalated":
            return "done"
        action = state.get("action_type")
        if action in ("general_guidance",):
            return "done"
        if action == "handoff":
            return "handoff"
        return "execute_tool"

    async def node_execute_support_action(
        self, state: SupportAgentState
    ) -> SupportAgentState:
        """Invoke authorized support ticket or escalation tools safely."""
        started = time.perf_counter()
        customer_uuid = uuid.UUID(str(state["verified_customer_id"]))
        action = state.get("action_type")
        category = state.get("issue_category", SupportIssueCategory.OTHER.value)
        summary = state.get("issue_summary", "Customer support inquiry")

        try:
            if action == "escalate":
                esc = await self._tools.create_escalation(
                    conversation_id=state["conversation_id"],
                    user_id=customer_uuid,
                    reason=state.get("escalation_reason") or summary,
                    issue_category=category,
                    ticket_id=state.get("ticket_reference"),
                    order_reference=state.get("order_reference"),
                )
                return {
                    **state,
                    "escalation_reference": esc.escalation_id,
                    "execution_status": "escalated",
                    "final_response": (
                        f"Your request has been escalated to a human support specialist "
                        f"(Reference: {esc.escalation_id})."
                    ),
                }

            if action == "list_tickets":
                tickets = await self._tools.get_customer_tickets(
                    user_id=customer_uuid,
                    limit=5,
                )
                if not tickets:
                    return {
                        **state,
                        "execution_status": "completed",
                        "final_response": "You do not have any open support tickets.",
                    }
                lines = [
                    f"- {t.ticket_id}: {t.subject} (status: {t.status})"
                    for t in tickets
                ]
                return {
                    **state,
                    "execution_status": "completed",
                    "final_response": "Your support tickets:\n" + "\n".join(lines),
                }

            if action == "ticket_lookup_or_reply" and state.get("ticket_reference"):
                tid = str(state["ticket_reference"])
                ticket = await self._tools.get_support_ticket(
                    ticket_id=tid,
                    user_id=customer_uuid,
                )
                if ticket.user_id != customer_uuid:
                    raise NotFoundError("Support ticket not found.")
                lower_msg = state["customer_message"].lower()
                if "reply" in lower_msg or "update" in lower_msg:
                    ticket = await self._tools.add_customer_reply(
                        ticket_id=tid,
                        user_id=customer_uuid,
                        message=state["customer_message"],
                    )
                return {
                    **state,
                    "ticket_reference": ticket.ticket_id,
                    "ticket_status": ticket.status,
                    "execution_status": "completed",
                    "final_response": (
                        f"Support Ticket {ticket.ticket_id}: status is '{ticket.status}' "
                        f"({ticket.subject})."
                    ),
                }

            # Create support ticket (idempotent per execution_id)
            ticket = await self._tools.create_support_ticket(
                user_id=customer_uuid,
                category=category,
                subject=summary[:120],
                description=state["customer_message"],
                order_reference=state.get("order_reference"),
                idempotency_key=state["execution_id"],
            )
            esc_ref: str | None = None
            if state.get("escalation_required"):
                esc = await self._tools.create_escalation(
                    conversation_id=state["conversation_id"],
                    user_id=customer_uuid,
                    reason=state.get("escalation_reason") or summary,
                    issue_category=category,
                    ticket_id=ticket.ticket_id,
                    order_reference=state.get("order_reference"),
                )
                esc_ref = esc.escalation_id

            duration_ms = (time.perf_counter() - started) * 1000.0
            logger.info(
                "support_agent_action_completed",
                execution_id=state["execution_id"],
                conversation_id=state["conversation_id"],
                issue_category=category,
                ticket_reference=ticket.ticket_id,
                escalation_reference=esc_ref,
                duration_ms=round(duration_ms, 2),
            )
            return {
                **state,
                "ticket_reference": ticket.ticket_id,
                "ticket_status": ticket.status,
                "escalation_reference": esc_ref,
                "execution_status": "completed",
                "final_response": (
                    f"I have logged your {category.replace('_', ' ')} concern under "
                    f"support ticket {ticket.ticket_id} (status: {ticket.status}). "
                    "Our support team will review your case."
                ),
            }
        except NotFoundError:
            return {
                **state,
                "execution_status": "completed",
                "final_response": "No matching support ticket was found on your account.",
            }
        except ServiceUnavailableError as exc:
            return {
                **state,
                "execution_status": "escalated",
                "escalation_required": True,
                "error_category": "service_unavailable",
                "error_message": str(exc),
                "final_response": (
                    "Automated support ticket creation is currently unavailable on "
                    "the backend. Please contact our support team directly."
                ),
            }

    def build_langgraph(self) -> Any | None:
        if importlib.util.find_spec("langgraph") is None:
            return None

        from langgraph.graph import END, StateGraph  # type: ignore[import-not-found]

        graph = StateGraph(SupportAgentState)
        graph.add_node("understand", self.node_understand_and_route)
        graph.add_node("execute_tool", self.node_execute_support_action)
        graph.set_entry_point("understand")
        graph.add_conditional_edges(
            "understand",
            self.route_after_understand,
            {
                "done": END,
                "handoff": END,
                "execute_tool": "execute_tool",
            },
        )
        graph.add_edge("execute_tool", END)
        return graph.compile()

    async def execute(
        self, request: SpecializedAgentRequest
    ) -> SpecializedAgentResult:
        initial: SupportAgentState = {
            "execution_id": request.execution_id,
            "correlation_id": request.correlation_id,
            "conversation_id": request.conversation_id,
            "user_id": request.user_id,
            "customer_message": request.user_message,
            "detected_intent": request.intent.value,
            "order_reference": request.entities.order_number,
            "extracted_entities": request.entities.model_dump(mode="json"),
            "execution_status": "pending",
        }

        compiled = self.build_langgraph()
        if compiled is not None:
            final_state: SupportAgentState = await compiled.ainvoke(initial)
        else:
            state = await self.node_understand_and_route(initial)
            if self.route_after_understand(state) == "execute_tool":
                final_state = await self.node_execute_support_action(state)
            else:
                final_state = state

        if final_state.get("action_type") == "handoff" and final_state.get("handoff_to"):
            return SpecializedAgentResult(
                agent_id=self.agent_id,
                status="handoff",
                handoff_to=final_state["handoff_to"],
                handoff_reason=final_state.get("handoff_reason"),
                response_text="Transferring to the order specialist.",
            )

        if final_state.get("execution_status") == "escalated":
            return SpecializedAgentResult(
                agent_id=self.agent_id,
                status="escalate",
                response_text=final_state.get("final_response") or "",
                escalation_reason=final_state.get("escalation_reason")
                or final_state.get("error_message"),
                error_category=final_state.get("error_category"),
                error_message=final_state.get("error_message"),
            )

        refs: list[str] = []
        if final_state.get("ticket_reference"):
            refs.append(str(final_state["ticket_reference"]))
        return SpecializedAgentResult(
            agent_id=self.agent_id,
            status="completed",
            response_text=final_state.get("final_response") or "",
            source_references=refs,
            metadata={
                "issue_category": final_state.get("issue_category"),
                "escalation_reference": final_state.get("escalation_reference"),
            },
        )
