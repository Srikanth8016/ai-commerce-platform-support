"""Allowlist-enforced MCP client for trusted internal/configured MCP servers."""

from __future__ import annotations

import asyncio
from typing import Any, Protocol

from pydantic import BaseModel, Field

from app.ai.guardrails.events import SecurityEventRecorder
from app.ai.guardrails.injection import assess_prompt_injection, sanitize_untrusted_text
from app.ai.mcp.server import McpToolDescriptor
from app.ai.tools.registry import ToolExecutionContext, ToolExecutionResult
from app.core.exceptions import ForbiddenError, ServiceUnavailableError


class McpServerConfig(BaseModel):
    """Trusted MCP server configuration with explicit tool allowlist."""

    server_id: str = Field(min_length=1, max_length=64)
    allowed_tools: tuple[str, ...] = ()
    timeout_seconds: float = Field(default=5.0, gt=0.1, le=30.0)
    enabled: bool = True


class McpTransportPort(Protocol):
    """Transport abstraction for connecting to an MCP server."""

    def list_tools(
        self,
        *,
        caller_agent: str,
        caller_permissions: tuple[str, ...] = (),
    ) -> list[McpToolDescriptor]: ...

    async def call_tool(
        self,
        *,
        name: str,
        arguments: dict[str, Any],
        ctx: ToolExecutionContext,
    ) -> ToolExecutionResult: ...


class McpClient:
    """Connects only to explicitly configured & allowlisted MCP servers."""

    def __init__(self, *, event_recorder: SecurityEventRecorder | None = None) -> None:
        self._servers: dict[str, tuple[McpServerConfig, McpTransportPort]] = {}
        self._events = event_recorder or SecurityEventRecorder()

    def register_trusted_server(
        self, config: McpServerConfig, transport: McpTransportPort
    ) -> None:
        self._servers[config.server_id] = (config, transport)

    def _get_trusted(self, server_id: str) -> tuple[McpServerConfig, McpTransportPort]:
        entry = self._servers.get(server_id)
        if entry is None:
            raise ForbiddenError(f"MCP server '{server_id}' is not in the trusted allowlist.")
        cfg, transport = entry
        if not cfg.enabled:
            raise ServiceUnavailableError(f"MCP server '{server_id}' is disabled.")
        return cfg, transport

    def discover_tools(
        self,
        *,
        server_id: str,
        caller_agent: str,
        caller_permissions: tuple[str, ...] = (),
    ) -> list[McpToolDescriptor]:
        cfg, transport = self._get_trusted(server_id)
        all_tools = transport.list_tools(
            caller_agent=caller_agent,
            caller_permissions=caller_permissions,
        )
        if not cfg.allowed_tools:
            return all_tools
        allowed = set(cfg.allowed_tools)
        return [t for t in all_tools if t.name in allowed]

    async def invoke_tool(
        self,
        *,
        server_id: str,
        tool_name: str,
        arguments: dict[str, Any],
        ctx: ToolExecutionContext,
    ) -> ToolExecutionResult:
        cfg, transport = self._get_trusted(server_id)
        if cfg.allowed_tools and tool_name not in cfg.allowed_tools:
            return ToolExecutionResult(
                tool_execution_id=ctx.tool_execution_id,
                tool_name=tool_name,
                tool_version="unknown",
                status="denied",
                error_category="mcp_tool_not_allowlisted",
                error_message=f"Tool '{tool_name}' is not allowlisted for '{server_id}'.",
            )
        try:
            res = await asyncio.wait_for(
                transport.call_tool(name=tool_name, arguments=arguments, ctx=ctx),
                timeout=cfg.timeout_seconds,
            )
        except (TimeoutError, OSError, ConnectionError) as exc:
            return ToolExecutionResult(
                tool_execution_id=ctx.tool_execution_id,
                tool_name=tool_name,
                tool_version="unknown",
                status="failed",
                error_category=type(exc).__name__,
                error_message=f"MCP server '{server_id}' unavailable: {exc}",
            )

        # Treat MCP responses as untrusted data: sanitize & flag injection attempts
        if res.output:
            sanitized_out: dict[str, Any] = {}
            for k, v in res.output.items():
                if isinstance(v, str):
                    threat = assess_prompt_injection(v)
                    if threat.blocked:
                        self._events.record(
                            category="suspicious_mcp_response",
                            severity="high",
                            tool_execution_id=ctx.tool_execution_id,
                            agent_execution_id=ctx.agent_execution_id,
                            detection_result=",".join(threat.matched_signals),
                            enforcement_action="sanitized",
                        )
                    sanitized_out[k] = sanitize_untrusted_text(v)
                else:
                    sanitized_out[k] = v
            return res.model_copy(update={"output": sanitized_out})
        return res
