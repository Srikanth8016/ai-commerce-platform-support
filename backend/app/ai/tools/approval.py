"""Human-in-the-loop (HITL) approval store and fingerprint verification for tools."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from pydantic import BaseModel

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError

ApprovalStatus = Literal["pending", "approved", "rejected", "expired"]


def compute_tool_fingerprint(tool_name: str, validated_input: dict[str, Any]) -> str:
    """Bind approval to exact tool name and canonicalized arguments."""
    payload = json.dumps(
        {"tool": tool_name, "input": validated_input},
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


class ToolApprovalRecord(BaseModel):
    """HITL approval state for sensitive or financial tool calls."""

    approval_reference: str
    tool_name: str
    calling_agent: str
    user_id: str | None
    request_fingerprint: str
    status: ApprovalStatus = "pending"
    approved_by: str | None = None
    expires_at: datetime
    created_at: datetime


class ToolApprovalStore:
    """Manages pending, approved, rejected, and expired tool approvals."""

    def __init__(self, *, default_ttl_minutes: int = 30) -> None:
        self._records: dict[str, ToolApprovalRecord] = {}
        self._ttl_minutes = max(1, default_ttl_minutes)

    def create_pending(
        self,
        *,
        tool_name: str,
        calling_agent: str,
        user_id: str | None,
        validated_input: dict[str, Any],
    ) -> ToolApprovalRecord:
        now = datetime.now(UTC)
        ref = f"apr-tool-{uuid.uuid4().hex[:10]}"
        rec = ToolApprovalRecord(
            approval_reference=ref,
            tool_name=tool_name,
            calling_agent=calling_agent,
            user_id=user_id,
            request_fingerprint=compute_tool_fingerprint(tool_name, validated_input),
            status="pending",
            expires_at=now + timedelta(minutes=self._ttl_minutes),
            created_at=now,
        )
        self._records[ref] = rec
        return rec

    def decide(
        self,
        *,
        approval_reference: str,
        decision: Literal["approved", "rejected"],
        actor_id: str,
        is_human_authorized: bool,
    ) -> ToolApprovalRecord:
        if not is_human_authorized:
            raise ForbiddenError("Only authorized human supervisors can approve tool actions.")
        rec = self._records.get(approval_reference)
        if rec is None:
            raise NotFoundError("Approval reference not found.")
        if datetime.now(UTC) > rec.expires_at:
            rec.status = "expired"
            raise ConflictError("Approval request has expired.")
        if rec.status != "pending":
            raise ConflictError(f"Approval is already in '{rec.status}' state.")
        rec.status = decision
        rec.approved_by = actor_id
        return rec

    def expire_record(self, approval_reference: str) -> None:
        rec = self._records.get(approval_reference)
        if rec is not None:
            rec.expires_at = datetime.now(UTC) - timedelta(seconds=1)
            rec.status = "expired"

    def verify_for_execution(
        self,
        *,
        approval_reference: str,
        tool_name: str,
        validated_input: dict[str, Any],
    ) -> ToolApprovalRecord:
        rec = self._records.get(approval_reference)
        if rec is None:
            raise NotFoundError("Approval reference not found.")
        if datetime.now(UTC) > rec.expires_at:
            rec.status = "expired"
            raise ConflictError("Approval has expired and cannot be executed.")
        if rec.status == "rejected":
            raise ForbiddenError("Approval was rejected and cannot be executed.")
        if rec.status != "approved":
            raise ConflictError(f"Approval is '{rec.status}', not approved.")
        expected_fp = compute_tool_fingerprint(tool_name, validated_input)
        if rec.request_fingerprint != expected_fp:
            raise ConflictError(
                "Approval cannot be reused for a materially changed tool request."
            )
        return rec
