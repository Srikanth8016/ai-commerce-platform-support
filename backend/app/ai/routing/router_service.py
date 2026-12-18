"""Centralized intelligent agent router enforcing registry, RBAC, and confidence policy."""

from __future__ import annotations

import time
from collections.abc import Iterable

from pydantic import BaseModel, Field

from app.ai.agents.registry import AgentRegistry, default_agent_registry
from app.ai.routing.entities import ExtractedEntitiesBundle
from app.ai.routing.intent_service import IntentDetectionResult
from app.ai.routing.taxonomy import (
    INTENT_TAXONOMY,
    ConfidencePolicy,
    CustomerIntent,
)
from app.core.logging import get_logger

logger = get_logger("app.ai.routing")


class RoutingDecision(BaseModel):
    """Structured routing decision produced by AgentRouterService."""

    conversation_id: str
    correlation_id: str
    detected_intent: CustomerIntent
    sub_intent: str | None = None
    confidence: float = Field(ge=0.0, le=1.0)
    entities: ExtractedEntitiesBundle
    selected_agent: str
    agent_operational: bool
    routing_reason: str
    requires_clarification: bool = False
    requires_human_intervention: bool = False
    missing_information: list[str] = Field(default_factory=list)
    clarification_prompt: str | None = None
    outcome: str = "routed"


class AgentRouterService:
    """Applies routing policy, RBAC checks, and confidence thresholds."""

    def __init__(
        self,
        *,
        registry: AgentRegistry | None = None,
        confidence_policy: ConfidencePolicy | None = None,
    ) -> None:
        self._registry = registry or default_agent_registry
        self._policy = confidence_policy or ConfidencePolicy()

    def route(
        self,
        *,
        conversation_id: str,
        correlation_id: str,
        detection: IntentDetectionResult,
        caller_permissions: Iterable[str] = (),
    ) -> RoutingDecision:
        """Produce a validated, RBAC-aware routing decision."""
        started = time.perf_counter()
        meta = INTENT_TAXONOMY[detection.intent]
        held_perms = set(caller_permissions)

        # 1. Unsupported or unknown intent -> safe fallback to supervisor
        if detection.intent in (
            CustomerIntent.UNSUPPORTED_REQUEST,
            CustomerIntent.UNKNOWN_INTENT,
        ):
            decision = self._build_decision(
                conversation_id=conversation_id,
                correlation_id=correlation_id,
                detection=detection,
                selected_agent="supervisor-agent",
                routing_reason=detection.routing_explanation,
                requires_clarification=(
                    detection.intent == CustomerIntent.UNKNOWN_INTENT
                ),
                requires_human_intervention=(
                    detection.intent == CustomerIntent.UNSUPPORTED_REQUEST
                ),
                clarification_prompt=(
                    "Could you clarify what you need help with (e.g., product search, "
                    "order status, return, or refund)?"
                    if detection.intent == CustomerIntent.UNKNOWN_INTENT
                    else None
                ),
                outcome="fallback",
            )
            self._log_routing(decision, started)
            return decision

        # 2. Low-confidence intent -> clarification rather than guessing an unrelated agent
        if detection.confidence < self._policy.clarification_threshold:
            decision = self._build_decision(
                conversation_id=conversation_id,
                correlation_id=correlation_id,
                detection=detection,
                selected_agent="supervisor-agent",
                routing_reason=(
                    f"Confidence ({detection.confidence:.2f}) is below clarification "
                    f"threshold ({self._policy.clarification_threshold:.2f})."
                ),
                requires_clarification=True,
                clarification_prompt=(
                    "I want to make sure I route your request accurately. Could you "
                    "provide a bit more detail?"
                ),
                outcome="clarification_needed",
            )
            self._log_routing(decision, started)
            return decision

        # 3. Missing required entities -> request clarification
        if detection.missing_information:
            missing_str = ", ".join(detection.missing_information)
            decision = self._build_decision(
                conversation_id=conversation_id,
                correlation_id=correlation_id,
                detection=detection,
                selected_agent="supervisor-agent",
                routing_reason=f"Missing required information: {missing_str}.",
                requires_clarification=True,
                clarification_prompt=f"Please provide your {missing_str} so I can assist.",
                outcome="clarification_needed",
            )
            self._log_routing(decision, started)
            return decision

        # 4. RBAC permission check (LLM cannot override authorization)
        required_perms = set(meta.required_permissions)
        if required_perms and not required_perms.issubset(held_perms):
            decision = self._build_decision(
                conversation_id=conversation_id,
                correlation_id=correlation_id,
                detection=detection,
                selected_agent="supervisor-agent",
                routing_reason="Caller lacks required permissions for target domain.",
                requires_human_intervention=True,
                outcome="unauthorized",
            )
            self._log_routing(decision, started)
            return decision

        # 5. Resolve target agent in AgentRegistry
        candidate_id = meta.default_agent_id
        agent = self._registry.get_agent(candidate_id)
        if agent is None or agent.status == "disabled":
            decision = self._build_decision(
                conversation_id=conversation_id,
                correlation_id=correlation_id,
                detection=detection,
                selected_agent="supervisor-agent",
                routing_reason=(
                    f"Target agent '{candidate_id}' is unavailable; routed to supervisor."
                ),
                requires_human_intervention=True,
                outcome="agent_unavailable",
            )
            self._log_routing(decision, started)
            return decision

        decision = self._build_decision(
            conversation_id=conversation_id,
            correlation_id=correlation_id,
            detection=detection,
            selected_agent=agent.agent_id,
            routing_reason=detection.routing_explanation,
            requires_clarification=False,
            requires_human_intervention=meta.escalation_recommended,
            outcome="escalated" if meta.escalation_recommended else "routed",
        )
        self._log_routing(decision, started)
        return decision

    def _build_decision(
        self,
        *,
        conversation_id: str,
        correlation_id: str,
        detection: IntentDetectionResult,
        selected_agent: str,
        routing_reason: str,
        requires_clarification: bool = False,
        requires_human_intervention: bool = False,
        clarification_prompt: str | None = None,
        outcome: str = "routed",
    ) -> RoutingDecision:
        return RoutingDecision(
            conversation_id=conversation_id,
            correlation_id=correlation_id,
            detected_intent=detection.intent,
            sub_intent=detection.sub_intent,
            confidence=detection.confidence,
            entities=detection.entities,
            selected_agent=selected_agent,
            agent_operational=self._registry.is_operational(selected_agent),
            routing_reason=routing_reason,
            requires_clarification=requires_clarification,
            requires_human_intervention=requires_human_intervention,
            missing_information=detection.missing_information,
            clarification_prompt=clarification_prompt,
            outcome=outcome,
        )

    @staticmethod
    def _log_routing(decision: RoutingDecision, started: float) -> None:
        duration_ms = (time.perf_counter() - started) * 1000.0
        logger.info(
            "ai_routing_completed",
            correlation_id=decision.correlation_id,
            conversation_id=decision.conversation_id,
            intent=decision.detected_intent.value,
            selected_agent=decision.selected_agent,
            confidence=decision.confidence,
            duration_ms=round(duration_ms, 2),
            outcome=decision.outcome,
        )
