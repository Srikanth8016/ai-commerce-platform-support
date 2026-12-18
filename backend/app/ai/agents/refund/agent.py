"""Refund Agent implementing policy, eligibility, HITL approval, and tracking."""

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
from app.ai.agents.refund.state import RefundAgentState
from app.ai.agents.refund.tools import RefundToolsPort
from app.ai.rag.grounding import GroundedAnswerRequest, GroundedAnswerService
from app.ai.rag.models import KnowledgeAccessScope
from app.ai.rag.retrieval import RagRetrievalService
from app.ai.rag.retrieval_schemas import RetrievalFilter
from app.ai.routing.entities import EntityExtractorService
from app.core.exceptions import AppError, NotFoundError
from app.core.logging import get_logger
from app.modules.refunds.models import RefundStatus

logger = get_logger("app.ai.refund")

_RETURN_NUM_RE = re.compile(r"\b(RET-[A-Za-z0-9\-]{2,32})\b", re.IGNORECASE)
_REFUND_NUM_RE = re.compile(r"\b(RFD-[A-Za-z0-9\-]{2,32})\b", re.IGNORECASE)
_DISPUTE_RE = re.compile(
    r"\b(dispute|exception|unfair|wrong\s+amount|override\s+policy|manager|conflict)\b",
    re.IGNORECASE,
)


class RefundAgent:
    """Specialized agent for authenticated refund eligibility, HITL approval, and tracking."""

    agent_id: str = "refund-agent"
    required_permissions: tuple[str, ...] = ()

    def __init__(
        self,
        *,
        tools: RefundToolsPort,
        entity_extractor: EntityExtractorService | None = None,
        retrieval_service: RagRetrievalService | None = None,
        grounded_service: GroundedAnswerService | None = None,
    ) -> None:
        self._tools = tools
        self._entities = entity_extractor or EntityExtractorService()
        self._retrieval = retrieval_service
        self._grounded = grounded_service

    async def node_understand_and_validate(
        self, state: RefundAgentState
    ) -> RefundAgentState:
        """Verify customer identity, classify refund action, and check required fields."""
        try:
            customer_uuid = uuid.UUID(str(state.get("user_id", "")))
        except ValueError:
            return {
                **state,
                "execution_status": "escalated",
                "escalation_required": True,
                "error_category": "unauthorized",
                "error_message": "Valid authenticated customer identity is required.",
                "final_response": "Authentication is required for refund inquiries.",
            }

        msg = state["customer_message"]
        lowered = msg.lower()
        entities = self._entities.extract(msg)
        order_ref = entities.order_number or state.get("order_reference")
        ret_match = _RETURN_NUM_RE.search(msg)
        return_ref = ret_match.group(1).upper() if ret_match else None
        rfd_match = _REFUND_NUM_RE.search(msg)
        refund_ref = rfd_match.group(1).upper() if rfd_match else None

        # 1. Policy exception / dispute / amount conflict -> escalate
        if _DISPUTE_RE.search(msg):
            return {
                **state,
                "verified_customer_id": str(customer_uuid),
                "order_reference": order_ref,
                "return_reference": return_ref,
                "refund_reference": refund_ref,
                "action_type": "escalate",
                "escalation_required": True,
                "escalation_reason": (
                    "Customer disputed refund eligibility/amount or requested a policy exception."
                ),
                "execution_status": "running",
            }

        # 2. Return eligibility/policy inquiry -> hand off to Return Agent
        if "return" in lowered and "refund" not in lowered and (
            "eligible" in lowered or "policy" in lowered or "start return" in lowered
        ):
            return {
                **state,
                "verified_customer_id": str(customer_uuid),
                "order_reference": order_ref,
                "action_type": "handoff",
                "handoff_to": "return-agent",
                "handoff_reason": "Customer inquiry concerns return eligibility or return policy.",
                "execution_status": "running",
            }

        # 3. Payment status inquiry -> hand off to Order Agent
        if "payment" in lowered and "refund" not in lowered:
            return {
                **state,
                "verified_customer_id": str(customer_uuid),
                "order_reference": order_ref,
                "action_type": "handoff",
                "handoff_to": "order-agent",
                "handoff_reason": "Customer inquiry concerns order payment status.",
                "execution_status": "running",
            }

        # 4. Track existing refund
        if refund_ref or (
            "refund" in lowered
            and any(kw in lowered for kw in ("status", "track", "where is", "my refund"))
        ):
            return {
                **state,
                "verified_customer_id": str(customer_uuid),
                "order_reference": order_ref,
                "refund_reference": refund_ref,
                "action_type": "track_refund",
                "execution_status": "running",
            }

        # 5. Refund policy lookup
        if "policy" in lowered:
            return {
                **state,
                "verified_customer_id": str(customer_uuid),
                "action_type": "policy_lookup",
                "execution_status": "running",
            }

        # 6. Eligibility or refund request requires order_reference
        if not order_ref:
            return {
                **state,
                "verified_customer_id": str(customer_uuid),
                "clarification_required": True,
                "missing_information": ["order_number"],
                "clarification_prompt": (
                    "Could you share your order number so I can check refund eligibility "
                    "and calculated amounts?"
                ),
                "execution_status": "completed",
            }

        is_request = any(
            kw in lowered
            for kw in (
                "request",
                "submit",
                "issue",
                "process",
                "want a refund",
                "give me a refund",
                "approve refund",
            )
        )
        return {
            **state,
            "verified_customer_id": str(customer_uuid),
            "order_reference": order_ref,
            "return_reference": return_ref,
            "refund_reason": msg[:200],
            "action_type": "request_refund" if is_request else "check_eligibility",
            "execution_status": "running",
        }

    @staticmethod
    def route_after_understand(state: RefundAgentState) -> str:
        if state.get("execution_status") == "escalated":
            return "escalate"
        if state.get("clarification_required"):
            return "clarify"
        if state.get("action_type") == "handoff":
            return "handoff"
        return "execute_tool"

    async def node_execute_refund_tool(
        self, state: RefundAgentState
    ) -> RefundAgentState:
        """Execute authoritative refund lookup, eligibility, HITL approval, or tracking."""
        start = time.perf_counter()
        action = state.get("action_type", "check_eligibility")
        customer_uuid = uuid.UUID(str(state["verified_customer_id"]))

        if action == "escalate":
            return {
                **state,
                "execution_status": "escalated",
                "escalation_required": True,
                "error_category": "policy_exception_or_dispute",
                "final_response": (
                    "I am escalating your refund inquiry to a human support specialist "
                    "for manual review."
                ),
            }

        try:
            if action == "policy_lookup":
                policy = await self._tools.get_refund_policy()
                if self._retrieval is not None and self._grounded is not None:
                    ret_res = await self._retrieval.retrieve(
                        query=state["customer_message"],
                        filters=RetrievalFilter(
                            document_type="refund_policy",
                            access_scope=KnowledgeAccessScope.PUBLIC,
                            published_only=True,
                        ),
                        strategy="hybrid",
                        top_k=3,
                    )
                    g_res = await self._grounded.generate_grounded_answer(
                        GroundedAnswerRequest(
                            execution_id=state.get("execution_id", "exec-rfd"),
                            conversation_id=state.get("conversation_id", "conv-rfd"),
                            agent_name=self.agent_id,
                            question=state["customer_message"],
                            structured_facts=policy.model_dump(mode="json"),
                            retrieval_response=ret_res,
                        )
                    )
                    if g_res.escalation_required:
                        return {
                            **state,
                            "policy_info": policy.model_dump(mode="json"),
                            "execution_status": "escalated",
                            "escalation_required": True,
                            "escalation_reason": g_res.escalation_reason,
                            "error_category": g_res.error_category,
                            "final_response": g_res.answer_text,
                        }
                    return {
                        **state,
                        "policy_info": policy.model_dump(mode="json"),
                        "execution_status": "completed",
                        "final_response": g_res.answer_text,
                    }
                return {
                    **state,
                    "policy_info": policy.model_dump(mode="json"),
                    "execution_status": "completed",
                    "final_response": f"Refund Policy ({policy.policy_name}): {policy.summary}",
                }

            if action == "track_refund":
                rfd_ref = state.get("refund_reference")
                if rfd_ref:
                    rfd = await self._tools.get_refund_by_reference(
                        refund_reference=rfd_ref,
                        user_id=customer_uuid,
                    )
                    if rfd.status == RefundStatus.FAILED:
                        return {
                            **state,
                            "refund_details": rfd.model_dump(mode="json"),
                            "execution_status": "escalated",
                            "escalation_required": True,
                            "error_category": "provider_refund_failed",
                            "escalation_reason": (
                                f"Provider refund {rfd.refund_number} failed "
                                f"({rfd.failure_code or 'unknown_error'})."
                            ),
                            "final_response": (
                                f"Refund {rfd.refund_number} ({rfd.amount} {rfd.currency}) "
                                f"failed with provider status: {rfd.failure_message or 'error'}. "
                                "I am escalating this to human support."
                            ),
                        }
                    return {
                        **state,
                        "refund_details": rfd.model_dump(mode="json"),
                        "execution_status": "completed",
                        "final_response": (
                            f"Refund {rfd.refund_number}: status is '{rfd.status.value}' "
                            f"for {rfd.amount} {rfd.currency} via {rfd.provider}."
                        ),
                    }

                refunds = await self._tools.get_customer_refunds(user_id=customer_uuid)
                if not refunds.items:
                    return {
                        **state,
                        "execution_status": "completed",
                        "final_response": "You do not have any refund records on your account.",
                    }
                failed = next(
                    (r for r in refunds.items if r.status == RefundStatus.FAILED), None
                )
                if failed is not None:
                    return {
                        **state,
                        "refund_details": failed.model_dump(mode="json"),
                        "execution_status": "escalated",
                        "escalation_required": True,
                        "error_category": "provider_refund_failed",
                        "escalation_reason": f"Refund {failed.refund_number} failed.",
                        "final_response": (
                            f"Refund {failed.refund_number} ({failed.amount} {failed.currency}) "
                            "encountered a provider failure and has been escalated "
                            "to human support."
                        ),
                    }
                lines = [
                    f"- {r.refund_number}: '{r.status.value}' ({r.amount} {r.currency})"
                    for r in refunds.items[:5]
                ]
                return {
                    **state,
                    "refund_list": [r.model_dump(mode="json") for r in refunds.items],
                    "execution_status": "completed",
                    "final_response": "Your refund records:\n" + "\n".join(lines),
                }

            order_ref = str(state["order_reference"])
            elig = await self._tools.check_refund_eligibility(
                order_reference=order_ref,
                user_id=customer_uuid,
                return_reference=state.get("return_reference"),
            )
            if not elig.eligible:
                return {
                    **state,
                    "eligibility_result": elig.model_dump(mode="json"),
                    "execution_status": "completed",
                    "final_response": (
                        f"Order {order_ref} is not currently eligible for a refund: "
                        f"{'; '.join(elig.reasons)} {elig.next_steps}"
                    ),
                }

            if action == "check_eligibility":
                return {
                    **state,
                    "eligibility_result": elig.model_dump(mode="json"),
                    "execution_status": "completed",
                    "final_response": (
                        f"Order {elig.order_number} is eligible for a refund of "
                        f"{elig.refundable_amount} {elig.currency} "
                        f"(previously refunded: {elig.previously_refunded_amount} "
                        f"{elig.currency}). {elig.next_steps}"
                    ),
                }

            # request_refund -> NEVER move money directly; create HITL approval request
            approval = await self._tools.create_refund_approval_request(
                user_id=customer_uuid,
                order_number=elig.order_number or order_ref,
                return_number=elig.return_number,
                requested_amount=elig.refundable_amount,
                currency=elig.currency,
                reason=state.get("refund_reason") or "Customer refund request",
                idempotency_key=state.get("execution_id"),
            )
            return {
                **state,
                "eligibility_result": elig.model_dump(mode="json"),
                "requires_approval": True,
                "approval_reference": approval.approval_reference,
                "approval_reason": (
                    f"Financial refund of {approval.requested_amount} {approval.currency} "
                    f"for order {approval.order_number} requires human supervisor approval."
                ),
                "execution_status": "awaiting_approval",
                "final_response": (
                    f"Your refund request for order {approval.order_number} "
                    f"({approval.requested_amount} {approval.currency}) has been submitted "
                    f"for human supervisor approval (reference: {approval.approval_reference}). "
                    "It is currently pending approval and has not been processed yet."
                ),
            }
        except NotFoundError:
            return {
                **state,
                "execution_status": "completed",
                "final_response": "No matching order or refund record was found on your account.",
            }
        except AppError as exc:
            return {
                **state,
                "execution_status": "escalated",
                "escalation_required": True,
                "error_category": type(exc).__name__,
                "error_message": exc.message,
                "final_response": (
                    f"Unable to process refund inquiry: {exc.message}. "
                    "Escalated to human support."
                ),
            }
        finally:
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            logger.info(
                "refund_agent.tool_executed",
                execution_id=state.get("execution_id"),
                conversation_id=state.get("conversation_id"),
                action=action,
                duration_ms=duration_ms,
            )

    def build_langgraph(self) -> Any | None:
        if importlib.util.find_spec("langgraph") is None:
            return None

        from langgraph.graph import END, StateGraph  # type: ignore[import-not-found]

        graph = StateGraph(RefundAgentState)
        graph.add_node("understand", self.node_understand_and_validate)
        graph.add_node("execute_tool", self.node_execute_refund_tool)
        graph.set_entry_point("understand")
        graph.add_conditional_edges(
            "understand",
            self.route_after_understand,
            {
                "clarify": END,
                "escalate": END,
                "handoff": END,
                "execute_tool": "execute_tool",
            },
        )
        graph.add_edge("execute_tool", END)
        return graph.compile()

    async def execute(
        self, request: SpecializedAgentRequest
    ) -> SpecializedAgentResult:
        initial: RefundAgentState = {
            "execution_id": request.execution_id,
            "correlation_id": request.correlation_id,
            "conversation_id": request.conversation_id,
            "user_id": request.user_id,
            "customer_message": request.user_message,
            "detected_intent": request.intent.value,
            "order_reference": request.entities.order_number,
            "execution_status": "pending",
        }

        compiled = self.build_langgraph()
        if compiled is not None:
            final_state: RefundAgentState = await compiled.ainvoke(initial)
        else:
            state = await self.node_understand_and_validate(initial)
            route = self.route_after_understand(state)
            if route == "execute_tool":
                final_state = await self.node_execute_refund_tool(state)
            else:
                final_state = state

        if final_state.get("action_type") == "handoff" and final_state.get("handoff_to"):
            return SpecializedAgentResult(
                agent_id=self.agent_id,
                status="handoff",
                handoff_to=final_state["handoff_to"],
                handoff_reason=final_state.get("handoff_reason"),
                response_text=f"Transferring to {final_state['handoff_to']}.",
            )

        if final_state.get("requires_approval"):
            return SpecializedAgentResult(
                agent_id=self.agent_id,
                status="needs_approval",
                requires_approval=True,
                approval_reference=final_state.get("approval_reference"),
                approval_reason=final_state.get("approval_reason"),
                response_text=final_state.get("final_response") or "",
                source_references=(
                    [str(final_state["approval_reference"])]
                    if final_state.get("approval_reference")
                    else []
                ),
            )

        if final_state.get("execution_status") == "escalated":
            return SpecializedAgentResult(
                agent_id=self.agent_id,
                status="escalate",
                response_text=(
                    final_state.get("final_response")
                    or "Escalated to human support."
                ),
                escalation_reason=(
                    final_state.get("escalation_reason")
                    or final_state.get("error_message")
                ),
                error_category=final_state.get("error_category"),
                error_message=final_state.get("error_message"),
            )

        refs: list[str] = []
        if final_state.get("refund_reference"):
            refs.append(str(final_state["refund_reference"]))
        return SpecializedAgentResult(
            agent_id=self.agent_id,
            status="completed",
            response_text=(
                final_state.get("final_response")
                or final_state.get("clarification_prompt")
                or ""
            ),
            source_references=refs,
            metadata={
                "missing_information": final_state.get("missing_information", []),
                "eligibility_result": final_state.get("eligibility_result"),
            },
        )
