"""Supervisor Agent and multi-agent LangGraph orchestration."""

from __future__ import annotations

import asyncio
import importlib.util
import time
import uuid
from typing import Any

from app.ai.agents.base import (
    SpecializedAgent,
    SpecializedAgentHandlerRegistry,
    SpecializedAgentRequest,
    SpecializedAgentResult,
)
from app.ai.agents.registry import AgentRegistry, default_agent_registry
from app.ai.graphs.routing_graph import RoutingGraphOrchestrator
from app.ai.guardrails.service import GuardrailService
from app.ai.memory.service import MemoryService
from app.ai.orchestration.aggregator import ResultAggregatorService
from app.ai.orchestration.policies import (
    HandoffRecord,
    OrchestrationLimits,
    validate_handoff,
)
from app.ai.orchestration.supervisor_state import (
    SupervisorOrchestrationResponse,
    SupervisorState,
)
from app.ai.routing.entities import ExtractedEntitiesBundle
from app.ai.routing.taxonomy import CustomerIntent
from app.core.exceptions import BadRequestError, ForbiddenError
from app.core.logging import get_logger

logger = get_logger("app.ai.supervisor")


class SupervisorOrchestrator:
    """Coordinates routing, specialized agent execution, handoffs, and escalation."""

    def __init__(
        self,
        *,
        registry: AgentRegistry | None = None,
        handlers: SpecializedAgentHandlerRegistry | None = None,
        routing_graph: RoutingGraphOrchestrator | None = None,
        aggregator: ResultAggregatorService | None = None,
        guardrails: GuardrailService | None = None,
        limits: OrchestrationLimits | None = None,
        memory_service: MemoryService | None = None,
    ) -> None:
        self._registry = registry or default_agent_registry
        self._handlers = handlers or SpecializedAgentHandlerRegistry()
        self._guardrails = guardrails or GuardrailService()
        self._routing_graph = routing_graph or RoutingGraphOrchestrator(
            guardrails=self._guardrails
        )
        self._aggregator = aggregator or ResultAggregatorService()
        self._limits = limits or OrchestrationLimits()
        self._memory = memory_service

    async def node_route(self, state: SupervisorState) -> SupervisorState:
        """Validate input and run Phase 7.3 routing graph."""
        step = state.get("step_count", 0) + 1
        decision = await self._routing_graph.run(
            conversation_id=state["conversation_id"],
            correlation_id=state["correlation_id"],
            user_message=state["user_message"],
            caller_permissions=state.get("caller_permissions", []),
        )
        return {
            **state,
            "step_count": step,
            "routing_decision": decision,
            "intent": decision.detected_intent.value,
            "extracted_entities": decision.entities,
            "current_agent": decision.selected_agent,
        }

    @staticmethod
    def route_after_routing(state: SupervisorState) -> str:
        """Determine next Supervisor path from RoutingDecision."""
        decision = state.get("routing_decision")
        if decision is None:
            return "escalate"
        if decision.outcome in ("blocked", "unauthorized"):
            return "escalate"
        if decision.requires_clarification:
            return "clarify"
        if decision.requires_human_intervention and decision.selected_agent == "supervisor-agent":
            return "escalate"
        return "dispatch"

    async def node_clarify(self, state: SupervisorState) -> SupervisorState:
        decision = state.get("routing_decision")
        prompt = (
            decision.clarification_prompt
            if decision and decision.clarification_prompt
            else "Could you please clarify your request?"
        )
        return {
            **state,
            "execution_status": "completed",
            "final_response": prompt,
        }

    async def node_dispatch_agent(self, state: SupervisorState) -> SupervisorState:
        """Validate selected agent readiness/permissions and execute with retry/timeout."""
        step = state.get("step_count", 0) + 1
        transitions = state.get("transition_count", 0) + 1
        if step > self._limits.max_graph_steps or transitions > self._limits.max_transitions:
            return {
                **state,
                "step_count": step,
                "transition_count": transitions,
                "execution_status": "escalated",
                "escalation_reference": f"esc-{uuid.uuid4().hex[:10]}",
                "error_category": "execution_limit_exceeded",
                "error_message": "Orchestration step or transition limit reached.",
                "final_response": (
                    "Your request requires human support review due to processing limits."
                ),
            }

        target_id = state.get("current_agent", "supervisor-agent")
        agent_def = self._registry.get_agent(target_id)
        handler = self._handlers.get(target_id)

        if (
            agent_def is None
            or not self._registry.is_operational(target_id)
            or handler is None
        ):
            return {
                **state,
                "step_count": step,
                "transition_count": transitions,
                "execution_status": "escalated",
                "escalation_reference": f"esc-{uuid.uuid4().hex[:10]}",
                "error_category": "agent_unavailable",
                "error_message": f"Agent '{target_id}' is not operational.",
                "final_response": (
                    "This specialized assistant is not yet operational. "
                    "Your request has been queued for human support."
                ),
            }

        try:
            self._guardrails.check_tool_authorization(
                user_permissions=state.get("caller_permissions", []),
                required_permissions=handler.required_permissions,
            )
        except ForbiddenError as exc:
            return {
                **state,
                "step_count": step,
                "transition_count": transitions,
                "execution_status": "escalated",
                "escalation_reference": f"esc-{uuid.uuid4().hex[:10]}",
                "error_category": "permission_denied",
                "error_message": str(exc),
                "final_response": (
                    "You do not have permission for this automated action. "
                    "A human supervisor can assist."
                ),
            }

        decision = state.get("routing_decision")
        intent = (
            decision.detected_intent
            if decision is not None
            else CustomerIntent.GENERAL_QUESTION
        )
        entities = (
            decision.entities
            if decision is not None
            else ExtractedEntitiesBundle()
        )
        req = SpecializedAgentRequest(
            execution_id=state["execution_id"],
            correlation_id=state["correlation_id"],
            conversation_id=state["conversation_id"],
            user_id=state["user_id"],
            user_message=state["user_message"],
            intent=intent,
            entities=entities,
            caller_permissions=tuple(state.get("caller_permissions", [])),
            handoff_count=len(state.get("handoff_history", [])),
        )

        result = await self._invoke_with_retry(handler, req)
        results = [*state.get("agent_results", []), result]
        visited = [*state.get("visited_agents", []), target_id]

        if result.status == "handoff" and result.handoff_to:
            try:
                handoff_rec: HandoffRecord = validate_handoff(
                    source_agent=target_id,
                    target_agent=result.handoff_to,
                    reason=result.handoff_reason or "Domain handoff",
                    visited_agents=visited,
                    handoff_count=len(state.get("handoff_history", [])),
                    limits=self._limits,
                    registry=self._registry,
                    caller_permissions=state.get("caller_permissions", []),
                    target_required_permissions=self._get_handler_perms(result.handoff_to),
                )
            except Exception as exc:
                return {
                    **state,
                    "step_count": step,
                    "transition_count": transitions,
                    "agent_results": results,
                    "visited_agents": visited,
                    "execution_status": "escalated",
                    "escalation_reference": f"esc-{uuid.uuid4().hex[:10]}",
                    "error_category": type(exc).__name__,
                    "error_message": str(exc),
                    "final_response": (
                        "Unable to transfer between assistants safely; "
                        "escalated to human support."
                    ),
                }

            return {
                **state,
                "step_count": step,
                "transition_count": transitions,
                "previous_agent": target_id,
                "current_agent": result.handoff_to,
                "agent_results": results,
                "visited_agents": visited,
                "handoff_history": [*state.get("handoff_history", []), handoff_rec],
                "execution_status": "running",
            }

        if result.status == "needs_approval" or result.requires_approval:
            return {
                **state,
                "step_count": step,
                "transition_count": transitions,
                "agent_results": results,
                "visited_agents": visited,
                "execution_status": "awaiting_approval",
                "approval_reference": (
                    result.approval_reference or f"apr-{uuid.uuid4().hex[:10]}"
                ),
                "final_response": (
                    result.response_text
                    or "This action requires human supervisor approval before execution."
                ),
            }

        if result.status in ("escalate", "failed"):
            return {
                **state,
                "step_count": step,
                "transition_count": transitions,
                "agent_results": results,
                "visited_agents": visited,
                "execution_status": "escalated",
                "escalation_reference": f"esc-{uuid.uuid4().hex[:10]}",
                "error_category": result.error_category or result.status,
                "error_message": result.error_message or result.escalation_reason,
                "final_response": (
                    result.response_text
                    or "Your request has been escalated to a human support specialist."
                ),
            }

        return {
            **state,
            "step_count": step,
            "transition_count": transitions,
            "agent_results": results,
            "visited_agents": visited,
            "execution_status": "running",
        }

    def _get_handler_perms(self, agent_id: str) -> tuple[str, ...]:
        handler = self._handlers.get(agent_id)
        return handler.required_permissions if handler is not None else ()

    async def _invoke_with_retry(
        self,
        handler: SpecializedAgent,
        req: SpecializedAgentRequest,
    ) -> SpecializedAgentResult:
        last_exc: Exception | None = None
        for attempt in range(self._limits.max_retries + 1):
            try:
                raw = await asyncio.wait_for(
                    handler.execute(req),
                    timeout=self._limits.per_agent_timeout_seconds,
                )
                return self._aggregator.validate_result(raw)
            except TimeoutError as exc:
                last_exc = exc
                if attempt >= self._limits.max_retries:
                    return SpecializedAgentResult(
                        agent_id=handler.agent_id,
                        status="failed",
                        error_category="agent_timeout",
                        error_message="Specialized agent timed out.",
                    )
            except Exception as exc:
                return SpecializedAgentResult(
                    agent_id=handler.agent_id,
                    status="failed",
                    error_category=type(exc).__name__,
                    error_message=str(exc),
                )
        assert last_exc is not None
        return SpecializedAgentResult(
            agent_id=handler.agent_id,
            status="failed",
            error_category="agent_timeout",
            error_message="Specialized agent timed out.",
        )

    @staticmethod
    def route_after_dispatch(state: SupervisorState) -> str:
        status = state.get("execution_status")
        if status == "running":
            last_results = state.get("agent_results", [])
            if last_results and last_results[-1].status == "handoff":
                return "handoff"
            return "aggregate"
        return "finalize"

    async def node_aggregate(self, state: SupervisorState) -> SupervisorState:
        try:
            aggregated = self._aggregator.aggregate(state.get("agent_results", []))
            return {
                **state,
                "execution_status": "completed",
                "final_response": aggregated.final_response,
            }
        except Exception as exc:
            return {
                **state,
                "execution_status": "escalated",
                "escalation_reference": f"esc-{uuid.uuid4().hex[:10]}",
                "error_category": type(exc).__name__,
                "error_message": str(exc),
                "final_response": (
                    "Unable to verify assistant output; escalated to human support."
                ),
            }

    async def node_escalate(self, state: SupervisorState) -> SupervisorState:
        decision = state.get("routing_decision")
        reason = (
            decision.routing_reason
            if decision is not None
            else "Escalated by Supervisor policy."
        )
        return {
            **state,
            "execution_status": "escalated",
            "escalation_reference": (
                state.get("escalation_reference") or f"esc-{uuid.uuid4().hex[:10]}"
            ),
            "error_category": state.get("error_category") or "human_escalation",
            "error_message": state.get("error_message") or reason,
            "final_response": (
                "Your request has been routed for human supervisor review."
            ),
        }

    def build_langgraph(self) -> Any | None:
        if importlib.util.find_spec("langgraph") is None:
            return None

        from langgraph.graph import END, StateGraph  # type: ignore[import-not-found]

        graph = StateGraph(SupervisorState)
        graph.add_node("route", self.node_route)
        graph.add_node("clarify", self.node_clarify)
        graph.add_node("dispatch", self.node_dispatch_agent)
        graph.add_node("aggregate", self.node_aggregate)
        graph.add_node("escalate", self.node_escalate)

        graph.set_entry_point("route")
        graph.add_conditional_edges(
            "route",
            self.route_after_routing,
            {
                "clarify": "clarify",
                "dispatch": "dispatch",
                "escalate": "escalate",
            },
        )
        graph.add_conditional_edges(
            "dispatch",
            self.route_after_dispatch,
            {
                "handoff": "dispatch",
                "aggregate": "aggregate",
                "finalize": END,
            },
        )
        graph.add_edge("clarify", END)
        graph.add_edge("aggregate", END)
        graph.add_edge("escalate", END)
        return graph.compile()

    async def run(
        self,
        *,
        conversation_id: str,
        user_id: str,
        user_message: str,
        correlation_id: str | None = None,
        caller_permissions: list[str] | None = None,
    ) -> SupervisorOrchestrationResponse:
        """Execute multi-agent orchestration with overall timeout and cancellation."""
        exec_id = f"exec-{uuid.uuid4().hex[:12]}"
        corr_id = correlation_id or str(uuid.uuid4())
        started = time.perf_counter()

        memory_ctx: dict[str, Any] | None = None
        if self._memory is not None:
            bundle = await self._memory.load_context(
                user_id=user_id,
                conversation_id=conversation_id,
            )
            memory_ctx = bundle.model_dump(mode="json")

        initial_state: SupervisorState = {
            "execution_id": exec_id,
            "correlation_id": corr_id,
            "conversation_id": conversation_id,
            "user_id": user_id,
            "user_message": user_message,
            "caller_permissions": caller_permissions or [],
            "current_agent": "supervisor-agent",
            "previous_agent": None,
            "agent_results": [],
            "handoff_history": [],
            "visited_agents": [],
            "transition_count": 0,
            "step_count": 0,
            "execution_status": "pending",
            "memory_context": memory_ctx,
        }

        try:
            final_state = await asyncio.wait_for(
                self._execute_graph(initial_state),
                timeout=self._limits.overall_timeout_seconds,
            )
        except asyncio.CancelledError:
            final_state = {
                **initial_state,
                "execution_status": "cancelled",
                "error_category": "cancelled",
                "error_message": "Orchestration was cancelled.",
                "final_response": "Request was cancelled.",
            }
        except TimeoutError:
            final_state = {
                **initial_state,
                "execution_status": "escalated",
                "escalation_reference": f"esc-{uuid.uuid4().hex[:10]}",
                "error_category": "overall_timeout",
                "error_message": "Overall orchestration timeout exceeded.",
                "final_response": "Request timed out and was escalated to human support.",
            }
        except BadRequestError as exc:
            final_state = {
                **initial_state,
                "execution_status": "blocked",
                "error_category": "BadRequestError",
                "error_message": str(exc),
                "final_response": str(exc),
            }
        except Exception as exc:
            final_state = {
                **initial_state,
                "execution_status": "failed",
                "error_category": type(exc).__name__,
                "error_message": "Unexpected orchestration failure.",
                "final_response": "An unexpected error occurred. Please try again.",
            }

        sources: list[str] = []
        for res in final_state.get("agent_results", []):
            for ref in res.source_references:
                if ref not in sources:
                    sources.append(ref)

        duration_ms = (time.perf_counter() - started) * 1000.0
        if self._memory is not None:
            await self._memory.record_turn(
                user_id=user_id,
                conversation_id=conversation_id,
                user_message=user_message,
                assistant_response=final_state.get("final_response"),
                detected_intent=final_state.get("intent"),
                current_agent=final_state.get("current_agent"),
            )
        logger.info(
            "supervisor_orchestration_completed",
            execution_id=exec_id,
            correlation_id=corr_id,
            conversation_id=conversation_id,
            status=final_state.get("execution_status", "failed"),
            selected_agent=final_state.get("current_agent", "supervisor-agent"),
            handoffs=len(final_state.get("handoff_history", [])),
            duration_ms=round(duration_ms, 2),
            error_category=final_state.get("error_category"),
        )

        return SupervisorOrchestrationResponse(
            execution_id=exec_id,
            correlation_id=corr_id,
            conversation_id=conversation_id,
            execution_status=final_state.get("execution_status", "failed"),
            selected_agent=final_state.get("current_agent", "supervisor-agent"),
            previous_agent=final_state.get("previous_agent"),
            intent=final_state.get("intent"),
            handoff_history=final_state.get("handoff_history", []),
            source_references=sources,
            approval_reference=final_state.get("approval_reference"),
            escalation_reference=final_state.get("escalation_reference"),
            final_response=final_state.get("final_response"),
            error_category=final_state.get("error_category"),
            error_message=final_state.get("error_message"),
        )

    async def _execute_graph(self, initial_state: SupervisorState) -> SupervisorState:
        compiled = self.build_langgraph()
        if compiled is not None:
            result: SupervisorState = await compiled.ainvoke(initial_state)
            return result

        state = await self.node_route(initial_state)
        next_step = self.route_after_routing(state)
        if next_step == "clarify":
            return await self.node_clarify(state)
        if next_step == "escalate":
            return await self.node_escalate(state)

        while True:
            state = await self.node_dispatch_agent(state)
            after = self.route_after_dispatch(state)
            if after == "handoff":
                continue
            if after == "aggregate":
                return await self.node_aggregate(state)
            return state
