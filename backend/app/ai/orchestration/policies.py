"""Centralized orchestration execution limits and handoff validation policies."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, datetime

from pydantic import BaseModel, Field

from app.ai.agents.registry import AgentRegistry
from app.core.exceptions import BadRequestError, ForbiddenError, ServiceUnavailableError


class OrchestrationLimits(BaseModel):
    """Centralized bounds preventing infinite loops and runaway executions."""

    max_transitions: int = Field(default=6, ge=1, le=20)
    max_graph_steps: int = Field(default=12, ge=1, le=40)
    max_handoffs: int = Field(default=2, ge=0, le=10)
    overall_timeout_seconds: float = Field(default=30.0, gt=0.0, le=180.0)
    per_agent_timeout_seconds: float = Field(default=12.0, gt=0.0, le=60.0)
    max_retries: int = Field(default=1, ge=0, le=3)


class HandoffRecord(BaseModel):
    """Audit-safe record of an agent-to-agent handoff transition."""

    source_agent: str
    target_agent: str
    reason: str
    step: int
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))


def validate_handoff(
    *,
    source_agent: str,
    target_agent: str,
    reason: str,
    visited_agents: Iterable[str],
    handoff_count: int,
    limits: OrchestrationLimits,
    registry: AgentRegistry,
    caller_permissions: Iterable[str],
    target_required_permissions: Iterable[str] = (),
) -> HandoffRecord:
    """Validate target existence, readiness, permissions, loops, and handoff depth."""
    if handoff_count >= limits.max_handoffs:
        raise BadRequestError(
            f"Maximum handoff depth ({limits.max_handoffs}) exceeded."
        )

    if target_agent == source_agent or target_agent in set(visited_agents):
        raise BadRequestError(
            f"Circular handoff detected targeting '{target_agent}'."
        )

    target_def = registry.get_agent(target_agent)
    if target_def is None:
        raise ServiceUnavailableError(
            f"Handoff target agent '{target_agent}' is not registered."
        )

    if not registry.is_operational(target_agent):
        raise ServiceUnavailableError(
            f"Handoff target agent '{target_agent}' is '{target_def.status}' "
            "and not operational."
        )

    held = set(caller_permissions)
    required = set(target_required_permissions)
    if required and not required.issubset(held):
        missing = sorted(required - held)
        raise ForbiddenError(
            f"Caller lacks permission(s) for handoff target '{target_agent}': "
            f"{', '.join(missing)}"
        )

    return HandoffRecord(
        source_agent=source_agent,
        target_agent=target_agent,
        reason=reason.strip() or "Domain handoff requested",
        step=handoff_count + 1,
    )
