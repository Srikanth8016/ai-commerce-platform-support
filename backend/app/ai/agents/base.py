"""Common interface and contract for specialized domain AI agents."""

from __future__ import annotations

from typing import Any, Literal, Protocol, runtime_checkable

from pydantic import BaseModel, Field

from app.ai.routing.entities import ExtractedEntitiesBundle
from app.ai.routing.taxonomy import CustomerIntent

SpecializedAgentStatus = Literal[
    "completed",
    "handoff",
    "needs_approval",
    "escalate",
    "failed",
]


class SpecializedAgentRequest(BaseModel):
    """Validated input passed from the Supervisor to a specialized agent."""

    execution_id: str = Field(min_length=1, max_length=64)
    correlation_id: str = Field(min_length=1, max_length=64)
    conversation_id: str = Field(min_length=1, max_length=64)
    user_id: str = Field(min_length=1, max_length=64)
    user_message: str = Field(min_length=1, max_length=2000)
    intent: CustomerIntent
    entities: ExtractedEntitiesBundle = Field(default_factory=ExtractedEntitiesBundle)
    caller_permissions: tuple[str, ...] = ()
    handoff_count: int = Field(default=0, ge=0)


class SpecializedAgentResult(BaseModel):
    """Structured output returned by a specialized agent to the Supervisor."""

    agent_id: str = Field(min_length=1, max_length=64)
    status: SpecializedAgentStatus
    response_text: str = Field(default="", max_length=2000)
    source_references: list[str] = Field(default_factory=list, max_length=20)
    handoff_to: str | None = Field(default=None, max_length=64)
    handoff_reason: str | None = Field(default=None, max_length=300)
    requires_approval: bool = False
    approval_reason: str | None = Field(default=None, max_length=300)
    approval_reference: str | None = Field(default=None, max_length=64)
    escalation_reason: str | None = Field(default=None, max_length=300)
    error_category: str | None = None
    error_message: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


@runtime_checkable
class SpecializedAgent(Protocol):
    """Protocol implemented by all domain-specific AI agents."""

    agent_id: str
    required_permissions: tuple[str, ...]

    async def execute(self, request: SpecializedAgentRequest) -> SpecializedAgentResult:
        """Execute domain workflow and return a validated SpecializedAgentResult."""
        ...


class SpecializedAgentHandlerRegistry:
    """Maps registered agent_id values to executable SpecializedAgent handlers."""

    def __init__(self) -> None:
        self._handlers: dict[str, SpecializedAgent] = {}

    def register(self, handler: SpecializedAgent) -> None:
        """Register an executable specialized agent handler."""
        self._handlers[handler.agent_id] = handler

    def get(self, agent_id: str) -> SpecializedAgent | None:
        """Retrieve an executable handler by agent_id, if registered."""
        return self._handlers.get(agent_id)
