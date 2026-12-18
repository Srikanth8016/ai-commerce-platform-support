"""LangGraph routing graph: Validation -> Intent -> Entities -> Policy -> Selection."""

from __future__ import annotations

import importlib.util
from typing import Any, TypedDict

from app.ai.guardrails.service import GuardrailService
from app.ai.routing.entities import ExtractedEntitiesBundle
from app.ai.routing.intent_service import IntentDetectionResult, IntentDetectionService
from app.ai.routing.router_service import AgentRouterService, RoutingDecision
from app.ai.routing.taxonomy import CustomerIntent


class RoutingGraphState(TypedDict, total=False):
    """Typed state passed through the LangGraph routing workflow."""

    conversation_id: str
    correlation_id: str
    user_message: str
    caller_permissions: list[str]
    sanitized_message: str
    blocked: bool
    block_reason: str | None
    detection: IntentDetectionResult | None
    decision: RoutingDecision | None
    error_message: str | None


class RoutingGraphOrchestrator:
    """Builds and runs the Phase 7.3 LangGraph routing pipeline."""

    def __init__(
        self,
        *,
        intent_service: IntentDetectionService | None = None,
        router_service: AgentRouterService | None = None,
        guardrails: GuardrailService | None = None,
    ) -> None:
        self._guardrails = guardrails or GuardrailService()
        self._intent_service = intent_service or IntentDetectionService(
            guardrails=self._guardrails
        )
        self._router_service = router_service or AgentRouterService()

    async def node_validate_input(self, state: RoutingGraphState) -> RoutingGraphState:
        check = self._guardrails.validate_user_input(state["user_message"])
        if not check.allowed:
            return {
                **state,
                "blocked": True,
                "block_reason": check.reason,
                "sanitized_message": check.sanitized_text or "",
            }
        return {
            **state,
            "blocked": False,
            "sanitized_message": check.sanitized_text or state["user_message"].strip(),
        }

    @staticmethod
    def route_after_validation(state: RoutingGraphState) -> str:
        return "blocked" if state.get("blocked") else "detect_intent"

    async def node_detect_intent(self, state: RoutingGraphState) -> RoutingGraphState:
        detection = await self._intent_service.detect(
            state["sanitized_message"],
            correlation_id=state.get("correlation_id"),
        )
        return {**state, "detection": detection}

    async def node_apply_routing_policy(
        self, state: RoutingGraphState
    ) -> RoutingGraphState:
        detection = state.get("detection")
        if detection is None:
            return {
                **state,
                "error_message": "Intent detection produced no result.",
            }
        decision = self._router_service.route(
            conversation_id=state["conversation_id"],
            correlation_id=state["correlation_id"],
            detection=detection,
            caller_permissions=state.get("caller_permissions", []),
        )
        return {**state, "decision": decision}

    async def node_handle_blocked(self, state: RoutingGraphState) -> RoutingGraphState:
        reason = state.get("block_reason") or "Blocked by input safety guardrail."
        decision = RoutingDecision(
            conversation_id=state["conversation_id"],
            correlation_id=state["correlation_id"],
            detected_intent=CustomerIntent.UNSUPPORTED_REQUEST,
            confidence=0.99,
            entities=ExtractedEntitiesBundle(),
            selected_agent="supervisor-agent",
            agent_operational=False,
            routing_reason=reason,
            requires_human_intervention=True,
            outcome="blocked",
        )
        return {**state, "decision": decision}

    def build_langgraph(self) -> Any | None:
        """Compile LangGraph StateGraph when langgraph is installed."""
        if importlib.util.find_spec("langgraph") is None:
            return None

        from langgraph.graph import END, StateGraph  # type: ignore[import-not-found]

        graph = StateGraph(RoutingGraphState)
        graph.add_node("validate_input", self.node_validate_input)
        graph.add_node("detect_intent", self.node_detect_intent)
        graph.add_node("apply_routing_policy", self.node_apply_routing_policy)
        graph.add_node("handle_blocked", self.node_handle_blocked)

        graph.set_entry_point("validate_input")
        graph.add_conditional_edges(
            "validate_input",
            self.route_after_validation,
            {
                "blocked": "handle_blocked",
                "detect_intent": "detect_intent",
            },
        )
        graph.add_edge("detect_intent", "apply_routing_policy")
        graph.add_edge("apply_routing_policy", END)
        graph.add_edge("handle_blocked", END)
        return graph.compile()

    async def run(
        self,
        *,
        conversation_id: str,
        correlation_id: str,
        user_message: str,
        caller_permissions: list[str] | None = None,
    ) -> RoutingDecision:
        """Execute the routing graph and return a validated RoutingDecision."""
        initial_state: RoutingGraphState = {
            "conversation_id": conversation_id,
            "correlation_id": correlation_id,
            "user_message": user_message,
            "caller_permissions": caller_permissions or [],
        }
        compiled = self.build_langgraph()
        if compiled is not None:
            final_state: RoutingGraphState = await compiled.ainvoke(initial_state)
        else:
            state = await self.node_validate_input(initial_state)
            if self.route_after_validation(state) == "blocked":
                final_state = await self.node_handle_blocked(state)
            else:
                state = await self.node_detect_intent(state)
                final_state = await self.node_apply_routing_policy(state)

        decision = final_state.get("decision")
        if decision is None:
            raise RuntimeError(
                final_state.get("error_message") or "Routing graph produced no decision."
            )
        return decision
