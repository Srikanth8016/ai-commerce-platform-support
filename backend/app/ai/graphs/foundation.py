"""LangGraph orchestration foundation with typed state, routing, and limits."""

from __future__ import annotations

import asyncio
import importlib.util
from typing import Any

from app.ai.guardrails.service import GuardrailService
from app.ai.state.agent_state import (
    AgentExecutionResult,
    AgentState,
    validate_agent_state,
)


def _classify_foundation_intent(message: str) -> str:
    lowered = message.lower()
    if any(word in lowered for word in ("refund", "money back")):
        return "refund"
    if any(word in lowered for word in ("return", "exchange")):
        return "return"
    if any(word in lowered for word in ("order", "track", "shipment", "delivery")):
        return "order"
    if any(word in lowered for word in ("buy", "product", "recommend", "price")):
        return "shopping"
    return "support"


class FoundationalOrchestrator:
    """Reusable LangGraph foundation runnable without external Groq network calls."""

    def __init__(self, *, guardrails: GuardrailService | None = None) -> None:
        self._guardrails = guardrails or GuardrailService()

    async def node_validate_input(self, state: AgentState) -> AgentState:
        """Validate state and run input guardrails."""
        validate_agent_state(state)
        step = state.get("step_count", 0) + 1
        self._guardrails.check_step_limit(
            step_count=step - 1,
            max_steps=state.get("max_steps", 6),
        )
        check = self._guardrails.validate_user_input(state["user_message"])
        if not check.allowed:
            return {
                **state,
                "step_count": step,
                "status": "blocked",
                "final_response": check.reason,
                "error_category": "guardrail_blocked",
                "error_message": check.reason,
            }
        return {
            **state,
            "step_count": step,
            "status": "running",
            "user_message": check.sanitized_text or state["user_message"],
        }

    @staticmethod
    def route_after_validation(state: AgentState) -> str:
        """Conditional edge routing blocked states directly to completion."""
        if state.get("status") == "blocked":
            return "blocked"
        return "route_intent"

    async def node_route_intent(self, state: AgentState) -> AgentState:
        """Classify customer intent deterministically at the foundation layer."""
        step = state.get("step_count", 0) + 1
        self._guardrails.check_step_limit(
            step_count=step - 1,
            max_steps=state.get("max_steps", 6),
        )
        intent = _classify_foundation_intent(state["user_message"])
        return {
            **state,
            "step_count": step,
            "intent": intent,
            "status": "completed",
            "final_response": f"Foundation graph routed intent '{intent}' safely.",
        }

    def build_langgraph(self) -> Any | None:
        """Compile a LangGraph StateGraph when langgraph is installed."""
        if importlib.util.find_spec("langgraph") is None:
            return None

        from langgraph.graph import END, StateGraph  # type: ignore[import-not-found]

        graph = StateGraph(AgentState)
        graph.add_node("validate_input", self.node_validate_input)
        graph.add_node("route_intent", self.node_route_intent)
        graph.set_entry_point("validate_input")
        graph.add_conditional_edges(
            "validate_input",
            self.route_after_validation,
            {
                "blocked": END,
                "route_intent": "route_intent",
            },
        )
        graph.add_edge("route_intent", END)
        return graph.compile()

    async def run(self, initial_state: AgentState) -> AgentExecutionResult:
        """Execute the foundational graph with cancellation and error handling."""
        try:
            compiled = self.build_langgraph()
            if compiled is not None:
                final_state: AgentState = await compiled.ainvoke(initial_state)
            else:
                state = await self.node_validate_input(initial_state)
                if self.route_after_validation(state) == "route_intent":
                    final_state = await self.node_route_intent(state)
                else:
                    final_state = state

            return AgentExecutionResult(
                execution_id=final_state["execution_id"],
                correlation_id=final_state["correlation_id"],
                conversation_id=final_state["conversation_id"],
                agent_id=final_state.get("current_agent", "supervisor-agent"),
                status=final_state.get("status", "completed"),
                intent=final_state.get("intent"),
                final_response=final_state.get("final_response"),
                requires_approval=final_state.get("requires_approval", False),
                approval_reason=final_state.get("approval_reason"),
                escalated=final_state.get("escalated", False),
                escalation_reason=final_state.get("escalation_reason"),
                step_count=final_state.get("step_count", 0),
                error_category=final_state.get("error_category"),
                error_message=final_state.get("error_message"),
            )
        except asyncio.CancelledError:
            return AgentExecutionResult(
                execution_id=initial_state["execution_id"],
                correlation_id=initial_state["correlation_id"],
                conversation_id=initial_state["conversation_id"],
                agent_id=initial_state.get("current_agent", "supervisor-agent"),
                status="cancelled",
                step_count=initial_state.get("step_count", 0),
                error_category="cancelled",
                error_message="Agent execution was cancelled.",
            )
        except Exception as exc:
            return AgentExecutionResult(
                execution_id=initial_state["execution_id"],
                correlation_id=initial_state["correlation_id"],
                conversation_id=initial_state["conversation_id"],
                agent_id=initial_state.get("current_agent", "supervisor-agent"),
                status="failed",
                step_count=initial_state.get("step_count", 0),
                error_category=type(exc).__name__,
                error_message=str(exc),
            )
