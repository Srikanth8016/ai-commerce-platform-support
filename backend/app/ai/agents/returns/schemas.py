"""Pydantic v2 schemas for Return Agent policy, eligibility, and submissions."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.modules.returns.models import ReturnReason, ReturnStatus


class ReturnPolicyInfo(BaseModel):
    """Safe summary of active backend return policy rules."""

    policy_name: str
    return_window_days: int
    allow_partial_returns: bool
    requires_delivery: bool = True
    summary: str


class EligibleOrderItemSummary(BaseModel):
    """Order item eligible for return with remaining returnable quantity."""

    order_item_id: uuid.UUID
    product_name: str
    purchased_quantity: int
    already_returned_quantity: int
    remaining_quantity: int


class ReturnEligibilityResult(BaseModel):
    """Authoritative return eligibility evaluation from backend services."""

    eligible: bool
    order_id: uuid.UUID | None = None
    order_number: str | None = None
    reasons: list[str] = Field(default_factory=list)
    eligible_items: list[EligibleOrderItemSummary] = Field(default_factory=list)
    next_steps: str


class ReturnSubmissionResult(BaseModel):
    """Confirmed return request created by ReturnService."""

    return_id: uuid.UUID
    return_number: str
    order_id: uuid.UUID
    status: ReturnStatus
    return_reason: ReturnReason
    requested_at: datetime
