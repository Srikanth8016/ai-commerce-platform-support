"""Typed Supervisor state and response models for multi-agent orchestration."""

from __future__ import annotations

from typing import Any, TypedDict

from pydantic import BaseModel, Field

from app.ai.agents.base import SpecializedAgentResult
from app.ai.orchestration.policies import HandoffRecord
from app.ai.routing.entities import ExtractedEntitiesBundle
from app.ai.routing.router_service import RoutingDecision
from app.ai.state.agent_state import ExecutionStatus


class SupervisorState(TypedDict, total=False):
    """Typed LangGraph state for Supervisor multi-agent coordination."""

    execution_id: str
    correlation_id: str
    conversation_id: str
    user_id: str
    user_message: str
    caller_permissions: list[str]
    current_agent: str
    previous_agent: str | None
    routing_decision: RoutingDecision | None
    intent: str | None
    extracted_entities: ExtractedEntitiesBundle | None
    agent_results: list[SpecializedAgentResult]
    handoff_history: list[HandoffRecord]
    visited_agents: list[str]
    transition_count: int
    step_count: int
    approval_reference: str | None
    escalation_reference: str | None
    execution_status: ExecutionStatus
    final_response: str | None
    error_category: str | None
    error_message: str | None
    memory_context: dict[str, Any] | None


class SupervisorOrchestrationResponse(BaseModel):
    """Structured orchestration outcome returned by SupervisorOrchestrator."""

    execution_id: str
    correlation_id: str
    conversation_id: str
    execution_status: ExecutionStatus
    selected_agent: str
    previous_agent: str | None = None
    intent: str | None = None
    handoff_history: list[HandoffRecord] = Field(default_factory=list)
    source_references: list[str] = Field(default_factory=list)
    approval_reference: str | None = None
    escalation_reference: str | None = None
    final_response: str | None = None
    error_category: str | None = None
    error_message: str | None = None
