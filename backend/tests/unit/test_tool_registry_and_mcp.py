"""Isolated unit tests for Phase 8.5 Tool Registry, Execution Engine & MCP."""

from __future__ import annotations

import asyncio
import uuid
from decimal import Decimal
from typing import Any

import pytest
from pydantic import BaseModel, Field

from app.ai.mcp import McpClient, McpServer, McpServerConfig
from app.ai.tools import (
    CentralToolRegistry,
    ToolApprovalStore,
    ToolDefinition,
    ToolExecutionContext,
    ToolExecutionEngine,
    register_default_ecommerce_tools,
)
from app.core.exceptions import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ServiceUnavailableError,
)
from app.modules.products.schemas import ProductResponse


class _EchoIn(BaseModel):
    message: str = Field(min_length=1, max_length=100)


class _EchoOut(BaseModel):
    echoed: str


def _make_ctx(
    *,
    agent: str = "support-agent",
    user_id: str | None = None,
    perms: tuple[str, ...] = (),
    idem: str | None = None,
    approval_ref: str | None = None,
) -> ToolExecutionContext:
    return ToolExecutionContext(
        agent_execution_id="exec-t1",
        conversation_id="conv-t1",
        calling_agent=agent,
        user_id=user_id or str(uuid.uuid4()),
        caller_permissions=perms,
        idempotency_key=idem,
        approval_reference=approval_ref,
    )


async def test_registry_permissions_validation_and_idempotency() -> None:
    reg = CentralToolRegistry()
    calls = 0

    async def _handler(inp: BaseModel, ctx: ToolExecutionContext) -> BaseModel:
        nonlocal calls
        del ctx
        calls += 1
        req = _EchoIn.model_validate(inp)
        return _EchoOut(echoed=req.message)

    defn = ToolDefinition(
        name="support.echo",
        description="Echo message safely",
        category="support",
        input_schema=_EchoIn,
        output_schema=_EchoOut,
        allowed_agents=("support-agent",),
        required_permissions=("support:read",),
        read_only=True,
        risk_level="read_only",
        idempotent=True,
        handler=_handler,
    )
    reg.register(defn)
    with pytest.raises(ConflictError):
        reg.register(defn)

    engine = ToolExecutionEngine(registry=reg)

    # Unknown tool
    unk = await engine.execute(tool_name="missing.tool", raw_input={}, ctx=_make_ctx())
    assert unk.status == "failed"
    assert unk.error_category == "NotFoundError"

    # Unauthorized agent
    denied_agent = await engine.execute(
        tool_name="support.echo",
        raw_input={"message": "hi"},
        ctx=_make_ctx(agent="shopping-agent", perms=("support:read",)),
    )
    assert denied_agent.status == "denied"

    # Missing permission
    denied_perm = await engine.execute(
        tool_name="support.echo",
        raw_input={"message": "hi"},
        ctx=_make_ctx(agent="support-agent", perms=()),
    )
    assert denied_perm.status == "denied"

    # Invalid input
    bad_in = await engine.execute(
        tool_name="support.echo",
        raw_input={"message": ""},
        ctx=_make_ctx(agent="support-agent", perms=("support:read",)),
    )
    assert bad_in.status == "failed"
    assert bad_in.error_category == "ValidationError"

    # Valid execution + idempotency cache hit
    ctx = _make_ctx(agent="support-agent", perms=("support:read",), idem="idem-1")
    ok1 = await engine.execute(tool_name="support.echo", raw_input={"message": "hello"}, ctx=ctx)
    ok2 = await engine.execute(tool_name="support.echo", raw_input={"message": "hello"}, ctx=ctx)
    assert ok1.status == "succeeded"
    assert ok1.output == {"echoed": "hello"}
    assert ok2.output == {"echoed": "hello"}
    assert calls == 1
    assert len(engine.audit_log) >= 4


async def test_hitl_approval_fingerprint_rejection_and_expiration() -> None:
    reg = CentralToolRegistry()
    approvals = ToolApprovalStore()

    async def _refund_exec(inp: BaseModel, ctx: ToolExecutionContext) -> BaseModel:
        del ctx
        req = _EchoIn.model_validate(inp)
        return _EchoOut(echoed=f"refunded:{req.message}")

    reg.register(
        ToolDefinition(
            name="refund.execute",
            description="Execute financial refund",
            category="refund",
            input_schema=_EchoIn,
            output_schema=_EchoOut,
            allowed_agents=("refund-agent",),
            read_only=False,
            risk_level="financial_irreversible",
            requires_approval=True,
            idempotent=True,
            handler=_refund_exec,
        )
    )
    engine = ToolExecutionEngine(registry=reg, approval_store=approvals)

    # 1. Without approval -> needs_approval
    pending = await engine.execute(
        tool_name="refund.execute",
        raw_input={"message": "RFD-1"},
        ctx=_make_ctx(agent="refund-agent"),
    )
    assert pending.status == "needs_approval"
    assert pending.approval_reference is not None

    # 2. LLM self-approval forbidden
    with pytest.raises(ForbiddenError):
        approvals.decide(
            approval_reference=pending.approval_reference,
            decision="approved",
            actor_id="refund-agent",
            is_human_authorized=False,
        )

    # 3. Human approves -> changed input rejected by fingerprint check
    approvals.decide(
        approval_reference=pending.approval_reference,
        decision="approved",
        actor_id="supervisor-1",
        is_human_authorized=True,
    )
    tampered = await engine.execute(
        tool_name="refund.execute",
        raw_input={"message": "RFD-999"},
        ctx=_make_ctx(agent="refund-agent", approval_ref=pending.approval_reference),
    )
    assert tampered.status == "denied"
    assert tampered.error_category == "ConflictError"

    # 4. Exact matching input executes cleanly
    approved_ok = await engine.execute(
        tool_name="refund.execute",
        raw_input={"message": "RFD-1"},
        ctx=_make_ctx(agent="refund-agent", approval_ref=pending.approval_reference),
    )
    assert approved_ok.status == "succeeded"
    assert approved_ok.output == {"echoed": "refunded:RFD-1"}

    # 5. Expired approval blocked
    pending2 = await engine.execute(
        tool_name="refund.execute",
        raw_input={"message": "RFD-2"},
        ctx=_make_ctx(agent="refund-agent"),
    )
    assert pending2.approval_reference is not None
    approvals.expire_record(pending2.approval_reference)
    expired_res = await engine.execute(
        tool_name="refund.execute",
        raw_input={"message": "RFD-2"},
        ctx=_make_ctx(agent="refund-agent", approval_ref=pending2.approval_reference),
    )
    assert expired_res.status == "denied"


async def test_timeout_retry_and_output_validation() -> None:
    reg = CentralToolRegistry()
    flaky_attempts = 0

    async def _flaky_read(inp: BaseModel, ctx: ToolExecutionContext) -> BaseModel:
        nonlocal flaky_attempts
        del ctx
        flaky_attempts += 1
        if flaky_attempts == 1:
            await asyncio.sleep(0.2)
        return _EchoOut(echoed=_EchoIn.model_validate(inp).message)

    async def _bad_output(inp: BaseModel, ctx: ToolExecutionContext) -> BaseModel:
        del inp, ctx
        return _EchoIn(message="wrong-schema")

    reg.register(
        ToolDefinition(
            name="product.flaky",
            description="Flaky read tool",
            category="product",
            input_schema=_EchoIn,
            output_schema=_EchoOut,
            allowed_agents=("product-agent",),
            read_only=True,
            idempotent=True,
            timeout_seconds=0.05,
            handler=_flaky_read,
        )
    )
    reg.register(
        ToolDefinition(
            name="product.bad_out",
            description="Bad output schema tool",
            category="product",
            input_schema=_EchoIn,
            output_schema=_EchoOut,
            allowed_agents=("product-agent",),
            handler=_bad_output,
        )
    )

    engine = ToolExecutionEngine(registry=reg, max_read_retries=1)
    retried = await engine.execute(
        tool_name="product.flaky",
        raw_input={"message": "ok"},
        ctx=_make_ctx(agent="product-agent"),
    )
    assert retried.status == "succeeded"
    assert flaky_attempts == 2

    bad_out = await engine.execute(
        tool_name="product.bad_out",
        raw_input={"message": "x"},
        ctx=_make_ctx(agent="product-agent"),
    )
    assert bad_out.status == "failed"
    assert bad_out.error_category == "ValidationError"


async def test_mcp_server_client_allowlist_and_catalog_registration() -> None:
    reg = CentralToolRegistry()

    class _FakeProdTools:
        async def get_product_details(self, pid: uuid.UUID) -> ProductResponse:
            from datetime import UTC, datetime

            now = datetime.now(UTC)
            return ProductResponse(
                id=pid,
                name="Studio Pro",
                slug="studio-pro",
                description="ANC",
                short_description="ANC",
                sku="SP-1",
                brand="AudioCore",
                base_price=Decimal("199.99"),
                sale_price=None,
                currency="USD",
                status="active",  # type: ignore[arg-type]
                is_featured=True,
                is_active=True,
                metadata={},
                category_ids=[],
                images=[],
                variants=[],
                average_rating=Decimal("4.5"),
                review_count=3,
                created_at=now,
                updated_at=now,
                created_by=None,
                updated_by=None,
            )

        def __getattr__(self, name: str) -> Any:
            raise NotImplementedError(name)

    names = register_default_ecommerce_tools(
        registry=reg,
        product_tools=_FakeProdTools(),  # type: ignore[arg-type]
    )
    assert "product.get_details" in names
    assert "inventory.check_availability" in names

    engine = ToolExecutionEngine(registry=reg)
    server = McpServer(registry=reg, engine=engine)
    listed = server.list_tools(caller_agent="product-agent")
    assert {t.name for t in listed} == {"product.get_details", "inventory.check_availability"}

    # Unauthenticated MCP call denied
    unauth = await server.call_tool(
        name="product.get_details",
        arguments={"product_id": str(uuid.uuid4())},
        ctx=ToolExecutionContext(
            agent_execution_id="e1",
            conversation_id="c1",
            calling_agent="product-agent",
            user_id=None,
        ),
    )
    assert unauth.status == "denied"

    client = McpClient()
    with pytest.raises(ForbiddenError):
        client.discover_tools(server_id="untrusted", caller_agent="product-agent")

    client.register_trusted_server(
        McpServerConfig(
            server_id="commerce-internal",
            allowed_tools=("product.get_details",),
            timeout_seconds=2.0,
        ),
        server,
    )
    allowed = client.discover_tools(
        server_id="commerce-internal",
        caller_agent="product-agent",
    )
    assert [t.name for t in allowed] == ["product.get_details"]

    blocked_tool = await client.invoke_tool(
        server_id="commerce-internal",
        tool_name="inventory.check_availability",
        arguments={"product_id": str(uuid.uuid4())},
        ctx=_make_ctx(agent="product-agent"),
    )
    assert blocked_tool.status == "denied"

    ok_res = await client.invoke_tool(
        server_id="commerce-internal",
        tool_name="product.get_details",
        arguments={"product_id": str(uuid.uuid4())},
        ctx=_make_ctx(agent="product-agent"),
    )
    assert ok_res.status == "succeeded"
    assert ok_res.output is not None
    assert ok_res.output["name"] == "Studio Pro"

    # Unavailable server degrades cleanly
    class _BrokenTransport:
        def list_tools(self, **kwargs: Any) -> list[Any]:
            del kwargs
            return []

        async def call_tool(self, **kwargs: Any) -> Any:
            del kwargs
            raise ConnectionError("MCP socket closed")

    client.register_trusted_server(
        McpServerConfig(server_id="down-mcp", allowed_tools=("product.get_details",)),
        _BrokenTransport(),
    )
    down_res = await client.invoke_tool(
        server_id="down-mcp",
        tool_name="product.get_details",
        arguments={"product_id": str(uuid.uuid4())},
        ctx=_make_ctx(agent="product-agent"),
    )
    assert down_res.status == "failed"
    assert down_res.error_category == "ConnectionError"

    # Ensure NotFoundError / ServiceUnavailableError imports used if needed
    assert NotFoundError is not None and ServiceUnavailableError is not None
