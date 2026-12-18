"""Typed agent state and execution context schemas for LangGraph orchestration."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any, Literal, TypedDict

from pydantic import BaseModel, Field

ExecutionStatus = Literal[
    "pending",
    "running",
    "awaiting_approval",
    "escalated",
    "completed",
    "failed",
    "cancelled",
    "blocked",
]


class ToolRequestItem(BaseModel):
    """Structured tool invocation request produced by an agent."""

    tool_name: str = Field(min_length=1, max_length=120)
    arguments: dict[str, Any] = Field(default_factory=dict)
    requires_approval: bool = False


class ToolResultItem(BaseModel):
    """Verified tool execution result returned by an authorized backend service."""

    tool_name: str = Field(min_length=1, max_length=120)
    success: bool
    output: dict[str, Any] = Field(default_factory=dict)
    error_message: str | None = None


class AgentState(TypedDict, total=False):
    """Shared LangGraph state containing only safe, necessary orchestration fields."""

    execution_id: str
    correlation_id: str
    conversation_id: str
    user_id: str
    session_id: str | None
    user_message: str
    history_ref: str | None
    current_agent: str
    intent: str | None
    entities: dict[str, Any]
    tool_requests: list[dict[str, Any]]
    tool_results: list[dict[str, Any]]
    requires_approval: bool
    approval_reason: str | None
    escalated: bool
    escalation_reason: str | None
    final_response: str | None
    status: ExecutionStatus
    step_count: int
    max_steps: int
    error_category: str | None
    error_message: str | None


class AgentExecutionContext(BaseModel):
    """Immutable caller context passed into the AgentExecutionService."""

    execution_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    correlation_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    conversation_id: str = Field(min_length=1, max_length=64)
    user_id: uuid.UUID
    session_id: str | None = None
    roles: tuple[str, ...] = ()
    permissions: tuple[str, ...] = ()
    max_steps: int = Field(default=6, ge=1, le=20)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class AgentExecutionResult(BaseModel):
    """Structured outcome returned after graph orchestration."""

    execution_id: str
    correlation_id: str
    conversation_id: str
    agent_id: str
    status: ExecutionStatus
    intent: str | None = None
    final_response: str | None = None
    requires_approval: bool = False
    approval_reason: str | None = None
    escalated: bool = False
    escalation_reason: str | None = None
    step_count: int = 0
    error_category: str | None = None
    error_message: str | None = None


_FORBIDDEN_STATE_KEYS = frozenset(
    {"api_key", "secret", "password", "token", "authorization", "groq_api_key"}
)


def validate_agent_state(state: AgentState) -> AgentState:
    """Validate required fields, step bounds, and absence of secret keys in state."""
    for key in state:
        if key.lower() in _FORBIDDEN_STATE_KEYS:
            raise ValueError(f"Forbidden secret key '{key}' in agent state.")

    if not str(state.get("conversation_id", "")).strip():
        raise ValueError("conversation_id is required in agent state.")
    if not str(state.get("user_id", "")).strip():
        raise ValueError("user_id is required in agent state.")
    if not str(state.get("user_message", "")).strip():
        raise ValueError("user_message is required in agent state.")

    step_count = state.get("step_count", 0)
    max_steps = state.get("max_steps", 6)
    if step_count < 0 or max_steps < 1:
        raise ValueError("Invalid step bounds in agent state.")
    if step_count > max_steps:
        raise ValueError(f"Agent execution exceeded max_steps ({max_steps}).")

    return state
