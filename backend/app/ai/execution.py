"""Centralized agent execution service enforcing registry, RBAC, and guardrails."""

from __future__ import annotations

import time

from app.ai.agents.registry import AgentRegistry, default_agent_registry
from app.ai.graphs.foundation import FoundationalOrchestrator
from app.ai.guardrails.service import GuardrailService
from app.ai.observability.logger import AiObservabilityService
from app.ai.state.agent_state import (
    AgentExecutionContext,
    AgentExecutionResult,
    AgentState,
)
from app.core.exceptions import NotFoundError, ServiceUnavailableError


class AgentExecutionService:
    """Coordinates agent resolution, guardrails, orchestration, and observability."""

    def __init__(
        self,
        *,
        registry: AgentRegistry | None = None,
        guardrails: GuardrailService | None = None,
        orchestrator: FoundationalOrchestrator | None = None,
        observability: AiObservabilityService | None = None,
    ) -> None:
        self._registry = registry or default_agent_registry
        self._guardrails = guardrails or GuardrailService()
        self._orchestrator = orchestrator or FoundationalOrchestrator(
            guardrails=self._guardrails
        )
        self._observability = observability or AiObservabilityService()

    async def execute(
        self,
        *,
        agent_id: str,
        user_message: str,
        context: AgentExecutionContext,
        allow_planned_foundation: bool = False,
    ) -> AgentExecutionResult:
        """Resolve an agent, enforce readiness, and run orchestration safely."""
        agent = self._registry.get_agent(agent_id)
        if agent is None:
            raise NotFoundError(f"Agent '{agent_id}' is not registered.")

        if not self._registry.is_operational(agent_id) and not allow_planned_foundation:
            raise ServiceUnavailableError(
                f"Agent '{agent_id}' is currently '{agent.status}' and not operational."
            )

        started = time.perf_counter()
        self._observability.log_execution_started(
            execution_id=context.execution_id,
            correlation_id=context.correlation_id,
            conversation_id=context.conversation_id,
            agent_id=agent_id,
        )

        initial_state: AgentState = {
            "execution_id": context.execution_id,
            "correlation_id": context.correlation_id,
            "conversation_id": context.conversation_id,
            "user_id": str(context.user_id),
            "session_id": context.session_id,
            "user_message": user_message,
            "current_agent": agent_id,
            "entities": {},
            "tool_requests": [],
            "tool_results": [],
            "requires_approval": False,
            "escalated": False,
            "status": "pending",
            "step_count": 0,
            "max_steps": context.max_steps,
        }

        result = await self._orchestrator.run(initial_state)
        duration_ms = (time.perf_counter() - started) * 1000.0

        if result.status == "blocked":
            self._observability.log_guardrail_triggered(
                execution_id=context.execution_id,
                correlation_id=context.correlation_id,
                agent_id=agent_id,
                reason=result.error_message or "guardrail_blocked",
            )
        elif result.status == "failed":
            self._observability.log_execution_failed(
                execution_id=context.execution_id,
                correlation_id=context.correlation_id,
                conversation_id=context.conversation_id,
                agent_id=agent_id,
                duration_ms=duration_ms,
                error_category=result.error_category or "execution_error",
            )
        else:
            self._observability.log_execution_completed(
                execution_id=context.execution_id,
                correlation_id=context.correlation_id,
                conversation_id=context.conversation_id,
                agent_id=agent_id,
                duration_ms=duration_ms,
                outcome=result.status,
            )

        return result
