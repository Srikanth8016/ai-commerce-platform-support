"""Pydantic v2 schemas for Refund Agent policy, eligibility, approval, and tracking."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class RefundPolicyInfo(BaseModel):
    """Safe summary of active backend refund policy rules."""

    policy_name: str
    return_window_days: int
    refund_shipping_on_defective: bool
    requires_return_approval: bool = True
    summary: str


class RefundEligibilityResult(BaseModel):
    """Authoritative refund eligibility and Decimal amount calculation from backend."""

    eligible: bool
    order_id: uuid.UUID | None = None
    order_number: str | None = None
    payment_status: str | None = None
    return_number: str | None = None
    return_status: str | None = None
    refundable_amount: Decimal = Decimal("0.00")
    previously_refunded_amount: Decimal = Decimal("0.00")
    remaining_refundable_balance: Decimal = Decimal("0.00")
    currency: str = "USD"
    requires_human_approval: bool = True
    reasons: list[str] = Field(default_factory=list)
    next_steps: str


class RefundApprovalRequestRecord(BaseModel):
    """Human-in-the-loop approval request created for refund review."""

    approval_reference: str
    order_number: str
    return_number: str | None = None
    requested_amount: Decimal
    currency: str = "USD"
    reason: str
    status: str = "pending_approval"
    created_at: datetime
