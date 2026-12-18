"""MCP Server exposing only approved, RBAC-validated tools."""

from __future__ import annotations

import importlib.util
from typing import Any

from pydantic import BaseModel

from app.ai.tools.engine import ToolExecutionEngine
from app.ai.tools.registry import (
    CentralToolRegistry,
    ToolExecutionContext,
    ToolExecutionResult,
    ToolRiskLevel,
)


class McpToolDescriptor(BaseModel):
    """MCP-compatible tool metadata exposed to trusted clients."""

    name: str
    description: str
    input_schema: dict[str, Any]
    read_only: bool
    risk_level: ToolRiskLevel


class McpServer:
    """In-process MCP server enforcing authentication, RBAC, and schema validation."""

    def __init__(
        self,
        *,
        registry: CentralToolRegistry,
        engine: ToolExecutionEngine,
        server_name: str = "ai-commerce-mcp",
    ) -> None:
        self.server_name = server_name
        self._registry = registry
        self._engine = engine

    @staticmethod
    def sdk_available() -> bool:
        return importlib.util.find_spec("mcp") is not None

    def list_tools(
        self,
        *,
        caller_agent: str,
        caller_permissions: tuple[str, ...] = (),
    ) -> list[McpToolDescriptor]:
        descriptors = self._registry.discover_for_agent(
            agent_id=caller_agent,
            caller_permissions=caller_permissions,
        )
        return [
            McpToolDescriptor(
                name=d.name,
                description=d.description,
                input_schema=d.input_json_schema,
                read_only=d.read_only,
                risk_level=d.risk_level,
            )
            for d in descriptors
        ]

    async def call_tool(
        self,
        *,
        name: str,
        arguments: dict[str, Any],
        ctx: ToolExecutionContext,
    ) -> ToolExecutionResult:
        if not ctx.user_id:
            return ToolExecutionResult(
                tool_execution_id=ctx.tool_execution_id,
                tool_name=name,
                tool_version="unknown",
                status="denied",
                error_category="unauthenticated_mcp_call",
                error_message="Authenticated user_id is required for MCP tool execution.",
            )
        return await self._engine.execute(
            tool_name=name,
            raw_input=arguments,
            ctx=ctx,
        )
