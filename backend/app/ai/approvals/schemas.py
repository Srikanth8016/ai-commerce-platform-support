"""Pydantic v2 schemas for HITL approval queues, decisions, and policies."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.ai.approvals.models import HITLApprovalStatus


class ApprovalPolicyConfig(BaseModel):
    """Configurable risk-based approval policy thresholds (never hardcoded)."""

    default_ttl_minutes: int = Field(default=30, ge=1, le=1440)
    require_approval_for_refund_execution: bool = True
    require_approval_for_exceptional_return: bool = True
    high_value_refund_threshold: Decimal | None = None
    allow_self_approval: bool = False


class ApprovalPolicyDecision(BaseModel):
    """Deterministic policy evaluation outcome."""

    requires_approval: bool
    risk_level: str
    required_permission: str
    required_levels: int = 1
    policy_name: str
    reason: str


class ApprovalCreateRequest(BaseModel):
    """Payload to create a persistent HITL approval request."""

    request_id: str = Field(min_length=4, max_length=128)
    operation_type: str = Field(min_length=2, max_length=64)
    requested_action: str = Field(min_length=2, max_length=128)
    requesting_agent: str = Field(min_length=2, max_length=64)
    requesting_user_id: uuid.UUID | None = None
    customer_id: uuid.UUID | None = None
    related_entity_type: str | None = Field(default=None, max_length=32)
    related_entity_ref: str | None = Field(default=None, max_length=128)
    payload_summary: dict[str, Any] = Field(default_factory=dict)
    amount: Decimal | None = None
    is_exception: bool = False
    thread_id: str | None = Field(default=None, max_length=128)
    checkpoint_state: dict[str, Any] = Field(default_factory=dict)
    trace_id: str | None = Field(default=None, max_length=64)
    correlation_id: str | None = Field(default=None, max_length=64)


class ApprovalAssignRequest(BaseModel):
    """Assign an approval request to a human reviewer."""

    reviewer_id: uuid.UUID


class ApprovalDecisionRequest(BaseModel):
    """Approve, reject, or request changes on an approval request."""

    comment: str = Field(min_length=3, max_length=1000)


class ApprovalHistoryResponse(BaseModel):
    """Immutable decision history record."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    approval_id: uuid.UUID
    actor_id: uuid.UUID | None
    actor_type: str
    previous_status: str
    new_status: str
    decision: str | None
    comment: str | None
    created_at: datetime


class ApprovalResponse(BaseModel):
    """Serialized HITL approval request (excludes raw sensitive credentials)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    request_id: str
    operation_type: str
    requested_action: str
    requesting_agent: str
    customer_id: uuid.UUID | None
    related_entity_type: str | None
    related_entity_ref: str | None
    risk_level: str
    payload_summary: dict[str, Any]
    status: HITLApprovalStatus
    required_permission: str
    assigned_reviewer_id: uuid.UUID | None
    reviewer_decision: str | None
    reviewer_comments: str | None
    policy_applied: str
    thread_id: str | None
    expires_at: datetime
    decided_at: datetime | None
    execution_result_ref: str | None
    failure_category: str | None
    created_at: datetime
    updated_at: datetime


class ApprovalListResponse(BaseModel):
    """Paginated approval queue response."""

    items: list[ApprovalResponse]
    total: int
    limit: int
    offset: int
