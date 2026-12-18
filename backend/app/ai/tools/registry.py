"""Centralized typed tool registry, risk classification, and audit models."""

from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.core.exceptions import ConflictError, NotFoundError

ToolRiskLevel = Literal[
    "read_only",
    "reversible_write",
    "sensitive_write",
    "financial_irreversible",
]

ToolCategory = Literal[
    "product",
    "inventory",
    "cart",
    "order",
    "return",
    "refund",
    "support",
    "knowledge",
]


class ToolExecutionContext(BaseModel):
    """Trusted execution context supplied by the orchestrator or MCP server."""

    tool_execution_id: str = Field(default_factory=lambda: f"tex-{uuid.uuid4().hex[:10]}")
    agent_execution_id: str
    conversation_id: str
    calling_agent: str
    user_id: str | None = None
    caller_permissions: tuple[str, ...] = ()
    idempotency_key: str | None = None
    approval_reference: str | None = None


class ToolExecutionResult(BaseModel):
    """Structured outcome returned by ToolExecutionEngine."""

    tool_execution_id: str
    tool_name: str
    tool_version: str
    status: Literal["succeeded", "needs_approval", "denied", "failed", "timed_out"]
    output: dict[str, Any] | None = None
    approval_reference: str | None = None
    idempotency_key: str | None = None
    duration_ms: float = 0.0
    error_category: str | None = None
    error_message: str | None = None


class ToolAuditRecord(BaseModel):
    """Credential-free audit record for every tool invocation attempt."""

    tool_execution_id: str
    agent_execution_id: str
    conversation_id: str
    tool_name: str
    tool_version: str
    calling_agent: str
    user_id: str | None
    permission_decision: Literal["allowed", "denied"]
    approval_reference: str | None = None
    input_valid: bool
    status: str
    duration_ms: float
    idempotency_key: str | None = None
    error_category: str | None = None
    recorded_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ToolPublicDescriptor(BaseModel):
    """Safe tool metadata exposed to agents and MCP discovery (excludes handlers)."""

    name: str
    description: str
    version: str
    category: ToolCategory
    input_json_schema: dict[str, Any]
    output_json_schema: dict[str, Any]
    read_only: bool
    risk_level: ToolRiskLevel
    requires_approval: bool
    timeout_seconds: float
    idempotent: bool
    enabled: bool


ToolHandlerFn = Callable[[BaseModel, ToolExecutionContext], Awaitable[BaseModel]]


class ToolDefinition:
    """Registered tool specification binding Pydantic schemas, policy, and handler."""

    def __init__(
        self,
        *,
        name: str,
        description: str,
        version: str = "1.0.0",
        category: ToolCategory,
        input_schema: type[BaseModel],
        output_schema: type[BaseModel],
        allowed_agents: tuple[str, ...],
        required_permissions: tuple[str, ...] = (),
        read_only: bool = True,
        risk_level: ToolRiskLevel = "read_only",
        requires_approval: bool = False,
        timeout_seconds: float = 10.0,
        idempotent: bool = True,
        enabled: bool = True,
        handler: ToolHandlerFn,
    ) -> None:
        self.name = name
        self.description = description
        self.version = version
        self.category = category
        self.input_schema = input_schema
        self.output_schema = output_schema
        self.allowed_agents = allowed_agents
        self.required_permissions = required_permissions
        self.read_only = read_only
        self.risk_level = risk_level
        self.requires_approval = requires_approval
        self.timeout_seconds = timeout_seconds
        self.idempotent = idempotent
        self.enabled = enabled
        self.handler = handler

    def to_public_descriptor(self) -> ToolPublicDescriptor:
        return ToolPublicDescriptor(
            name=self.name,
            description=self.description,
            version=self.version,
            category=self.category,
            input_json_schema=self.input_schema.model_json_schema(),
            output_json_schema=self.output_schema.model_json_schema(),
            read_only=self.read_only,
            risk_level=self.risk_level,
            requires_approval=self.requires_approval,
            timeout_seconds=self.timeout_seconds,
            idempotent=self.idempotent,
            enabled=self.enabled,
        )


class CentralToolRegistry:
    """Centralized registry enforcing uniqueness and permission-aware discovery."""

    def __init__(self) -> None:
        self._tools: dict[str, ToolDefinition] = {}

    def register(self, definition: ToolDefinition, *, replace: bool = False) -> None:
        if definition.name in self._tools and not replace:
            raise ConflictError(f"Tool '{definition.name}' is already registered.")
        self._tools[definition.name] = definition

    def get(self, name: str) -> ToolDefinition:
        tool = self._tools.get(name)
        if tool is None:
            raise NotFoundError(f"Unknown tool '{name}'.")
        return tool

    def list_all(self) -> list[ToolPublicDescriptor]:
        return [t.to_public_descriptor() for t in self._tools.values()]

    def discover_for_agent(
        self,
        *,
        agent_id: str,
        caller_permissions: tuple[str, ...] = (),
    ) -> list[ToolPublicDescriptor]:
        held = set(caller_permissions)
        return [
            t.to_public_descriptor()
            for t in self._tools.values()
            if t.enabled
            and agent_id in t.allowed_agents
            and set(t.required_permissions).issubset(held)
        ]
