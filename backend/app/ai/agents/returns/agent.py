"""Return Agent implementing policy, eligibility, submission, and tracking."""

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
from app.ai.agents.returns.state import ReturnAgentState
from app.ai.agents.returns.tools import ReturnToolsPort
from app.ai.rag.grounding import GroundedAnswerRequest, GroundedAnswerService
from app.ai.rag.models import KnowledgeAccessScope
from app.ai.rag.retrieval import RagRetrievalService
from app.ai.rag.retrieval_schemas import RetrievalFilter
from app.ai.routing.entities import EntityExtractorService
from app.ai.routing.taxonomy import CustomerIntent
from app.core.exceptions import AppError, NotFoundError
from app.core.logging import get_logger
from app.modules.returns.models import ReturnReason
from app.modules.returns.schemas import ReturnItemCreateInput

logger = get_logger("app.ai.returns")

_RETURN_NUM_RE = re.compile(r"\b(RET-[A-Za-z0-9\-]{2,32})\b", re.IGNORECASE)
_DISPUTE_RE = re.compile(
    r"\b(dispute|exception|unfair|wrong\s+decision|override\s+policy|manager)\b",
    re.IGNORECASE,
)


def _infer_return_reason(message: str) -> ReturnReason | None:
    lowered = message.lower()
    if "defective" in lowered or "broken" in lowered:
        return ReturnReason.DEFECTIVE
    if "damaged" in lowered:
        return ReturnReason.DAMAGED
    if "wrong item" in lowered:
        return ReturnReason.WRONG_ITEM
    if "missing" in lowered:
        return ReturnReason.MISSING_ITEM
    if "size" in lowered or "fit" in lowered:
        return ReturnReason.SIZE_OR_FIT
    if "not as described" in lowered:
        return ReturnReason.NOT_AS_DESCRIBED
    if "changed mind" in lowered or "no longer need" in lowered:
        return ReturnReason.CHANGED_MIND
    return None


class ReturnAgent:
    """Specialized agent for authenticated return policy, eligibility, and requests."""

    agent_id: str = "return-agent"
    required_permissions: tuple[str, ...] = ()

    def __init__(
        self,
        *,
        tools: ReturnToolsPort,
        entity_extractor: EntityExtractorService | None = None,
        retrieval_service: RagRetrievalService | None = None,
        grounded_service: GroundedAnswerService | None = None,
    ) -> None:
        self._tools = tools
        self._entities = entity_extractor or EntityExtractorService()
        self._retrieval = retrieval_service
        self._grounded = grounded_service

    async def node_understand_and_validate(
        self, state: ReturnAgentState
    ) -> ReturnAgentState:
        """Verify customer identity, classify return action, and check required fields."""
        try:
            customer_uuid = uuid.UUID(str(state.get("user_id", "")))
        except ValueError:
            return {
                **state,
                "execution_status": "escalated",
                "escalation_required": True,
                "error_category": "unauthorized",
                "error_message": "Valid authenticated customer identity is required.",
                "final_response": "Authentication is required for return requests.",
            }

        msg = state["customer_message"]
        lowered = msg.lower()
        entities = self._entities.extract(msg)
        order_ref = entities.order_number or state.get("order_reference")
        ret_match = _RETURN_NUM_RE.search(msg)
        return_ref = ret_match.group(1).upper() if ret_match else None
        reason = _infer_return_reason(msg)

        # 1. Policy dispute / exception -> escalate to human support
        if _DISPUTE_RE.search(msg):
            return {
                **state,
                "verified_customer_id": str(customer_uuid),
                "order_reference": order_ref,
                "return_reference": return_ref,
                "action_type": "escalate",
                "escalation_required": True,
                "escalation_reason": (
                    "Customer requested a return policy exception or disputed eligibility."
                ),
                "execution_status": "running",
            }

        # 2. Refund inquiry -> hand off to Refund Agent
        if "refund status" in lowered or (
            "refund" in lowered and "return" not in lowered
        ):
            return {
                **state,
                "verified_customer_id": str(customer_uuid),
                "order_reference": order_ref,
                "action_type": "handoff",
                "handoff_to": "refund-agent",
                "handoff_reason": "Customer inquiry concerns refund processing/status.",
                "execution_status": "running",
            }

        # 3. Track existing return
        if return_ref or ("return" in lowered and "status" in lowered):
            return {
                **state,
                "verified_customer_id": str(customer_uuid),
                "return_reference": return_ref,
                "action_type": "track_return",
                "execution_status": "running",
            }

        # 4. Return policy lookup
        intent = state.get("detected_intent", CustomerIntent.RETURN_REQUEST.value)
        if intent == CustomerIntent.RETURN_POLICY_INQUIRY.value or "policy" in lowered:
            return {
                **state,
                "verified_customer_id": str(customer_uuid),
                "action_type": "policy_lookup",
                "execution_status": "running",
            }

        # 5. Eligibility or return submission requires order_reference
        if not order_ref:
            return {
                **state,
                "verified_customer_id": str(customer_uuid),
                "clarification_required": True,
                "missing_information": ["order_number"],
                "clarification_prompt": (
                    "Could you share your order number so I can check return eligibility?"
                ),
                "execution_status": "completed",
            }

        is_submit = any(
            kw in lowered
            for kw in ("submit", "initiate", "create", "start return", "want to return")
        )
        if is_submit and reason is None:
            return {
                **state,
                "verified_customer_id": str(customer_uuid),
                "order_reference": order_ref,
                "clarification_required": True,
                "missing_information": ["return_reason"],
                "clarification_prompt": (
                    "Please share the reason for your return (for example: damaged, "
                    "defective, wrong item, size or fit, or changed mind)."
                ),
                "execution_status": "completed",
            }

        return {
            **state,
            "verified_customer_id": str(customer_uuid),
            "order_reference": order_ref,
            "return_reason": reason.value if reason else None,
            "quantity": entities.quantity,
            "action_type": "submit_return" if is_submit else "check_eligibility",
            "execution_status": "running",
        }

    @staticmethod
    def route_after_understand(state: ReturnAgentState) -> str:
        if state.get("execution_status") == "escalated":
            return "escalate"
        if state.get("clarification_required"):
            return "clarify"
        if state.get("action_type") == "handoff":
            return "handoff"
        return "execute_tool"

    async def node_execute_return_tool(
        self, state: ReturnAgentState
    ) -> ReturnAgentState:
        """Execute verified backend return tools without inventing policy or IDs."""
        started = time.perf_counter()
        customer_uuid = uuid.UUID(str(state["verified_customer_id"]))
        action = state.get("action_type")

        try:
            if action == "escalate":
                return {
                    **state,
                    "execution_status": "escalated",
                    "final_response": (
                        "Your return dispute has been escalated to a human support "
                        "specialist for review."
                    ),
                }

            if action == "policy_lookup":
                policy = await self._tools.get_return_policy()
                if self._retrieval is not None and self._grounded is not None:
                    ret_res = await self._retrieval.retrieve(
                        query=state["customer_message"],
                        filters=RetrievalFilter(
                            document_type="return_policy",
                            access_scope=KnowledgeAccessScope.PUBLIC,
                            published_only=True,
                        ),
                        strategy="hybrid",
                        top_k=3,
                    )
                    g_res = await self._grounded.generate_grounded_answer(
                        GroundedAnswerRequest(
                            execution_id=state.get("execution_id", "exec-ret"),
                            conversation_id=state.get("conversation_id", "conv-ret"),
                            agent_name=self.agent_id,
                            question=state["customer_message"],
                            structured_facts=policy.model_dump(mode="json"),
                            retrieval_response=ret_res,
                        )
                    )
                    if g_res.escalation_required:
                        return {
                            **state,
                            "policy_summary": policy.model_dump(mode="json"),
                            "execution_status": "escalated",
                            "escalation_required": True,
                            "escalation_reason": g_res.escalation_reason,
                            "error_category": g_res.error_category,
                            "final_response": g_res.answer_text,
                        }
                    return {
                        **state,
                        "policy_summary": policy.model_dump(mode="json"),
                        "execution_status": "completed",
                        "final_response": g_res.answer_text,
                    }
                return {
                    **state,
                    "policy_summary": policy.model_dump(mode="json"),
                    "execution_status": "completed",
                    "final_response": f"Return Policy ({policy.policy_name}): {policy.summary}",
                }

            if action == "track_return":
                ret_ref = state.get("return_reference")
                if ret_ref:
                    ret = await self._tools.get_return_by_reference(
                        return_reference=ret_ref,
                        user_id=customer_uuid,
                    )
                    return {
                        **state,
                        "return_request_details": ret.model_dump(mode="json"),
                        "execution_status": "completed",
                        "final_response": (
                            f"Return {ret.return_number}: status is '{ret.status.value}' "
                            f"(reason: {ret.return_reason.value})."
                        ),
                    }
                returns = await self._tools.get_customer_returns(user_id=customer_uuid)
                if not returns.items:
                    return {
                        **state,
                        "execution_status": "completed",
                        "final_response": "You do not have any return requests on record.",
                    }
                lines = [
                    f"- {r.return_number}: status '{r.status.value}'"
                    for r in returns.items[:5]
                ]
                return {
                    **state,
                    "execution_status": "completed",
                    "final_response": "Your return requests:\n" + "\n".join(lines),
                }

            order_ref = str(state["order_reference"])
            raw_reason = state.get("return_reason")
            reason_enum = (
                ReturnReason(raw_reason)
                if raw_reason is not None
                else ReturnReason.OTHER
            )
            elig = await self._tools.check_return_eligibility(
                order_reference=order_ref,
                user_id=customer_uuid,
                return_reason=reason_enum,
            )

            if not elig.eligible or elig.order_id is None:
                return {
                    **state,
                    "eligibility_result": elig.model_dump(mode="json"),
                    "execution_status": "completed",
                    "final_response": (
                        f"Order {order_ref} is not eligible for return: "
                        f"{'; '.join(elig.reasons)}. {elig.next_steps}"
                    ),
                }

            if action == "check_eligibility":
                return {
                    **state,
                    "eligibility_result": elig.model_dump(mode="json"),
                    "execution_status": "completed",
                    "final_response": (
                        f"Order {elig.order_number} is eligible for return "
                        f"({len(elig.eligible_items)} eligible item(s)). {elig.next_steps}"
                    ),
                }

            # Submit return request using first eligible item & requested/remaining qty
            first_item = elig.eligible_items[0]
            req_qty = state.get("quantity") or first_item.remaining_quantity
            created = await self._tools.submit_return_request(
                user_id=customer_uuid,
                order_id=elig.order_id,
                return_reason=reason_enum,
                items=[
                    ReturnItemCreateInput(
                        order_item_id=first_item.order_item_id,
                        quantity=req_qty,
                    )
                ],
                description=state["customer_message"],
                idempotency_key=state["execution_id"],
            )
            duration_ms = (time.perf_counter() - started) * 1000.0
            logger.info(
                "return_agent_submission_completed",
                execution_id=state["execution_id"],
                conversation_id=state["conversation_id"],
                return_number=created.return_number,
                status=created.status.value,
                duration_ms=round(duration_ms, 2),
            )
            return {
                **state,
                "return_reference": created.return_number,
                "return_request_details": created.model_dump(mode="json"),
                "execution_status": "completed",
                "final_response": (
                    f"Return request {created.return_number} has been submitted "
                    f"(status: '{created.status.value}'). Our team will review it "
                    "and notify you of next steps."
                ),
            }
        except NotFoundError:
            return {
                **state,
                "execution_status": "completed",
                "final_response": "No matching order or return request was found on your account.",
            }
        except AppError as exc:
            return {
                **state,
                "execution_status": "completed",
                "error_category": type(exc).__name__,
                "error_message": exc.message,
                "final_response": f"Unable to process return request: {exc.message}",
            }

    def build_langgraph(self) -> Any | None:
        if importlib.util.find_spec("langgraph") is None:
            return None

        from langgraph.graph import END, StateGraph  # type: ignore[import-not-found]

        graph = StateGraph(ReturnAgentState)
        graph.add_node("understand", self.node_understand_and_validate)
        graph.add_node("execute_tool", self.node_execute_return_tool)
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
        initial: ReturnAgentState = {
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
            final_state: ReturnAgentState = await compiled.ainvoke(initial)
        else:
            state = await self.node_understand_and_validate(initial)
            route = self.route_after_understand(state)
            if route == "execute_tool":
                final_state = await self.node_execute_return_tool(state)
            else:
                final_state = state

        if final_state.get("action_type") == "handoff" and final_state.get("handoff_to"):
            return SpecializedAgentResult(
                agent_id=self.agent_id,
                status="handoff",
                handoff_to=final_state["handoff_to"],
                handoff_reason=final_state.get("handoff_reason"),
                response_text="Transferring to the refund specialist.",
            )

        if final_state.get("execution_status") == "escalated":
            return SpecializedAgentResult(
                agent_id=self.agent_id,
                status="escalate",
                response_text=final_state.get("final_response")
                or "Escalated to human support.",
                escalation_reason=final_state.get("escalation_reason")
                or final_state.get("error_message"),
                error_category=final_state.get("error_category"),
                error_message=final_state.get("error_message"),
            )

        refs: list[str] = []
        if final_state.get("return_reference"):
            refs.append(str(final_state["return_reference"]))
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
