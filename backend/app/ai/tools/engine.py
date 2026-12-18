"""Shared ToolExecutionEngine enforcing RBAC, schemas, HITL approval, and audits."""

from __future__ import annotations

import asyncio
import time
import uuid
from typing import TYPE_CHECKING, Any

from pydantic import ValidationError

from app.ai.approvals.models import HITLApprovalStatus
from app.ai.approvals.schemas import ApprovalCreateRequest
from app.ai.approvals.service import compute_approval_fingerprint
from app.ai.tools.approval import ToolApprovalStore

if TYPE_CHECKING:
    from app.ai.approvals.service import HITLApprovalService
from app.ai.tools.registry import (
    CentralToolRegistry,
    ToolAuditRecord,
    ToolExecutionContext,
    ToolExecutionResult,
)
from app.core.exceptions import AppError, ConflictError, ForbiddenError, NotFoundError
from app.core.logging import get_logger

logger = get_logger("app.ai.tools.engine")


class ToolExecutionEngine:
    """Executes registered tools with strict policy, timeout, idempotency, and audit."""

    def __init__(
        self,
        *,
        registry: CentralToolRegistry,
        approval_store: ToolApprovalStore | None = None,
        hitl_service: HITLApprovalService | None = None,
        max_read_retries: int = 1,
    ) -> None:
        self._registry = registry
        self._approvals = approval_store or ToolApprovalStore()
        self._hitl = hitl_service
        self._max_read_retries = max(0, min(max_read_retries, 2))
        self._idempotency_cache: dict[tuple[str, str], ToolExecutionResult] = {}
        self.audit_log: list[ToolAuditRecord] = []

    def _record_audit(
        self,
        *,
        ctx: ToolExecutionContext,
        tool_name: str,
        tool_version: str,
        permission_decision: str,
        input_valid: bool,
        status: str,
        duration_ms: float,
        approval_reference: str | None = None,
        error_category: str | None = None,
    ) -> None:
        rec = ToolAuditRecord(
            tool_execution_id=ctx.tool_execution_id,
            agent_execution_id=ctx.agent_execution_id,
            conversation_id=ctx.conversation_id,
            tool_name=tool_name,
            tool_version=tool_version,
            calling_agent=ctx.calling_agent,
            user_id=ctx.user_id,
            permission_decision=permission_decision,  # type: ignore[arg-type]
            approval_reference=approval_reference,
            input_valid=input_valid,
            status=status,
            duration_ms=duration_ms,
            idempotency_key=ctx.idempotency_key,
            error_category=error_category,
        )
        self.audit_log.append(rec)
        logger.info(
            "ai.tool_executed",
            tool_execution_id=rec.tool_execution_id,
            agent_execution_id=rec.agent_execution_id,
            conversation_id=rec.conversation_id,
            tool_name=rec.tool_name,
            calling_agent=rec.calling_agent,
            permission_decision=rec.permission_decision,
            status=rec.status,
            duration_ms=rec.duration_ms,
            error_category=rec.error_category,
        )

    async def execute(
        self,
        *,
        tool_name: str,
        raw_input: dict[str, Any],
        ctx: ToolExecutionContext,
    ) -> ToolExecutionResult:
        started = time.perf_counter()
        try:
            tool = self._registry.get(tool_name)
        except NotFoundError as exc:
            dur = round((time.perf_counter() - started) * 1000, 2)
            self._record_audit(
                ctx=ctx,
                tool_name=tool_name,
                tool_version="unknown",
                permission_decision="denied",
                input_valid=False,
                status="failed",
                duration_ms=dur,
                error_category="NotFoundError",
            )
            return ToolExecutionResult(
                tool_execution_id=ctx.tool_execution_id,
                tool_name=tool_name,
                tool_version="unknown",
                status="failed",
                duration_ms=dur,
                error_category="NotFoundError",
                error_message=exc.message,
            )

        if not tool.enabled:
            dur = round((time.perf_counter() - started) * 1000, 2)
            self._record_audit(
                ctx=ctx,
                tool_name=tool.name,
                tool_version=tool.version,
                permission_decision="denied",
                input_valid=False,
                status="denied",
                duration_ms=dur,
                error_category="tool_disabled",
            )
            return ToolExecutionResult(
                tool_execution_id=ctx.tool_execution_id,
                tool_name=tool.name,
                tool_version=tool.version,
                status="denied",
                duration_ms=dur,
                error_category="tool_disabled",
                error_message=f"Tool '{tool.name}' is disabled.",
            )

        # Agent allowlist & RBAC permission check
        held_perms = set(ctx.caller_permissions)
        if ctx.calling_agent not in tool.allowed_agents or not set(
            tool.required_permissions
        ).issubset(held_perms):
            dur = round((time.perf_counter() - started) * 1000, 2)
            self._record_audit(
                ctx=ctx,
                tool_name=tool.name,
                tool_version=tool.version,
                permission_decision="denied",
                input_valid=False,
                status="denied",
                duration_ms=dur,
                error_category="permission_denied",
            )
            return ToolExecutionResult(
                tool_execution_id=ctx.tool_execution_id,
                tool_name=tool.name,
                tool_version=tool.version,
                status="denied",
                duration_ms=dur,
                error_category="permission_denied",
                error_message=(
                    f"Agent '{ctx.calling_agent}' is not authorized to run '{tool.name}'."
                ),
            )

        # Strict Pydantic input validation
        try:
            validated_in = tool.input_schema.model_validate(raw_input)
        except ValidationError as exc:
            dur = round((time.perf_counter() - started) * 1000, 2)
            self._record_audit(
                ctx=ctx,
                tool_name=tool.name,
                tool_version=tool.version,
                permission_decision="allowed",
                input_valid=False,
                status="failed",
                duration_ms=dur,
                error_category="ValidationError",
            )
            return ToolExecutionResult(
                tool_execution_id=ctx.tool_execution_id,
                tool_name=tool.name,
                tool_version=tool.version,
                status="failed",
                duration_ms=dur,
                error_category="ValidationError",
                error_message=str(exc),
            )

        canonical_in = validated_in.model_dump(mode="json")

        # HITL approval enforcement
        if tool.requires_approval or tool.risk_level == "financial_irreversible":
            if not ctx.approval_reference:
                if self._hitl is not None:
                    req_uid = uuid.UUID(ctx.user_id) if ctx.user_id else None
                    created_apr, _ = await self._hitl.create_approval_request(
                        ApprovalCreateRequest(
                            request_id=ctx.idempotency_key or ctx.tool_execution_id,
                            operation_type=tool.name,
                            requested_action=tool.name,
                            requesting_agent=ctx.calling_agent,
                            requesting_user_id=req_uid,
                            customer_id=req_uid,
                            payload_summary=canonical_in,
                            thread_id=ctx.conversation_id,
                            correlation_id=ctx.agent_execution_id,
                        )
                    )
                    apr_ref = str(created_apr.id)
                else:
                    pending = self._approvals.create_pending(
                        tool_name=tool.name,
                        calling_agent=ctx.calling_agent,
                        user_id=ctx.user_id,
                        validated_input=canonical_in,
                    )
                    apr_ref = pending.approval_reference
                dur = round((time.perf_counter() - started) * 1000, 2)
                self._record_audit(
                    ctx=ctx,
                    tool_name=tool.name,
                    tool_version=tool.version,
                    permission_decision="allowed",
                    input_valid=True,
                    status="needs_approval",
                    duration_ms=dur,
                    approval_reference=apr_ref,
                )
                return ToolExecutionResult(
                    tool_execution_id=ctx.tool_execution_id,
                    tool_name=tool.name,
                    tool_version=tool.version,
                    status="needs_approval",
                    approval_reference=apr_ref,
                    duration_ms=dur,
                )
            try:
                if self._hitl is not None:
                    apr_id = uuid.UUID(ctx.approval_reference)
                    apr = await self._hitl.get_approval(apr_id)
                    if apr.status != HITLApprovalStatus.APPROVED:
                        raise ForbiddenError(
                            f"Approval is '{apr.status.value}', not approved."
                        )
                    expected_fp = compute_approval_fingerprint(
                        operation_type=tool.name,
                        payload_summary=canonical_in,
                    )
                    raw_rec = await self._hitl._repo.get_by_id(apr_id)
                    if raw_rec is None or raw_rec.request_fingerprint != expected_fp:
                        raise ConflictError(
                            "Approval cannot be reused for a materially changed request."
                        )
                else:
                    self._approvals.verify_for_execution(
                        approval_reference=ctx.approval_reference,
                        tool_name=tool.name,
                        validated_input=canonical_in,
                    )
            except (NotFoundError, ConflictError, ForbiddenError, ValueError) as exc:
                dur = round((time.perf_counter() - started) * 1000, 2)
                err_msg = exc.message if isinstance(exc, AppError) else str(exc)
                self._record_audit(
                    ctx=ctx,
                    tool_name=tool.name,
                    tool_version=tool.version,
                    permission_decision="allowed",
                    input_valid=True,
                    status="denied",
                    duration_ms=dur,
                    approval_reference=ctx.approval_reference,
                    error_category=type(exc).__name__,
                )
                return ToolExecutionResult(
                    tool_execution_id=ctx.tool_execution_id,
                    tool_name=tool.name,
                    tool_version=tool.version,
                    status="denied",
                    approval_reference=ctx.approval_reference,
                    duration_ms=dur,
                    error_category=type(exc).__name__,
                    error_message=err_msg,
                )

        # Idempotency deduplication
        if tool.idempotent and ctx.idempotency_key:
            cache_key = (tool.name, ctx.idempotency_key)
            cached = self._idempotency_cache.get(cache_key)
            if cached is not None:
                return cached.model_copy(
                    update={"tool_execution_id": ctx.tool_execution_id}
                )

        # Execute with timeout & safe retry ONLY for idempotent read-only tools
        attempts = (self._max_read_retries + 1) if (tool.read_only and tool.idempotent) else 1
        last_err: Exception | None = None
        for _attempt in range(attempts):
            try:
                raw_out = await asyncio.wait_for(
                    tool.handler(validated_in, ctx),
                    timeout=tool.timeout_seconds,
                )
                validated_out = tool.output_schema.model_validate(raw_out)
                dur = round((time.perf_counter() - started) * 1000, 2)
                res = ToolExecutionResult(
                    tool_execution_id=ctx.tool_execution_id,
                    tool_name=tool.name,
                    tool_version=tool.version,
                    status="succeeded",
                    output=validated_out.model_dump(mode="json"),
                    approval_reference=ctx.approval_reference,
                    idempotency_key=ctx.idempotency_key,
                    duration_ms=dur,
                )
                if tool.idempotent and ctx.idempotency_key:
                    self._idempotency_cache[(tool.name, ctx.idempotency_key)] = res
                self._record_audit(
                    ctx=ctx,
                    tool_name=tool.name,
                    tool_version=tool.version,
                    permission_decision="allowed",
                    input_valid=True,
                    status="succeeded",
                    duration_ms=dur,
                    approval_reference=ctx.approval_reference,
                )
                return res
            except TimeoutError as exc:
                last_err = exc
                continue
            except (ValidationError, AppError, Exception) as exc:
                dur = round((time.perf_counter() - started) * 1000, 2)
                err_cat = type(exc).__name__
                err_msg = exc.message if isinstance(exc, AppError) else str(exc)
                self._record_audit(
                    ctx=ctx,
                    tool_name=tool.name,
                    tool_version=tool.version,
                    permission_decision="allowed",
                    input_valid=True,
                    status="failed",
                    duration_ms=dur,
                    approval_reference=ctx.approval_reference,
                    error_category=err_cat,
                )
                return ToolExecutionResult(
                    tool_execution_id=ctx.tool_execution_id,
                    tool_name=tool.name,
                    tool_version=tool.version,
                    status="failed",
                    duration_ms=dur,
                    error_category=err_cat,
                    error_message=err_msg,
                )

        dur = round((time.perf_counter() - started) * 1000, 2)
        self._record_audit(
            ctx=ctx,
            tool_name=tool.name,
            tool_version=tool.version,
            permission_decision="allowed",
            input_valid=True,
            status="timed_out",
            duration_ms=dur,
            error_category=type(last_err).__name__ if last_err else "TimeoutError",
        )
        return ToolExecutionResult(
            tool_execution_id=ctx.tool_execution_id,
            tool_name=tool.name,
            tool_version=tool.version,
            status="timed_out",
            duration_ms=dur,
            error_category="TimeoutError",
            error_message=f"Tool '{tool.name}' timed out after {tool.timeout_seconds}s.",
        )
