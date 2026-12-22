"""Pydantic v2 schemas for Admin Customers and Users Directory endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.users.models import AccountStatus


class AccountStatusActionRequest(BaseModel):
    """Optional reason payload for account suspend, reactivate, or deactivate actions."""

    model_config = ConfigDict(extra="forbid")

    reason: str | None = Field(default=None, max_length=255)


class AccountStatusHistoryResponse(BaseModel):
    """Serialized audit record of an account status transition."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    previous_status: str | None
    new_status: str
    reason: str | None
    changed_by: uuid.UUID | None
    created_at: datetime


class CustomerOrderSummary(BaseModel):
    """Aggregated order statistics for a customer."""

    total_orders: int = 0
    completed_orders: int = 0
    cancelled_orders: int = 0
    total_spent: Decimal = Decimal("0.00")
    last_order_at: datetime | None = None


class CustomerSupportSummary(BaseModel):
    """Aggregated support ticket statistics for a customer."""

    total_tickets: int = 0
    open_tickets: int = 0
    escalated_tickets: int = 0
    resolved_tickets: int = 0
    last_ticket_at: datetime | None = None


class AdminCustomerSummaryResponse(BaseModel):
    """Safe customer/user directory row (never exposes credentials or tokens)."""

    id: uuid.UUID
    email: str
    first_name: str
    last_name: str
    full_name: str
    phone_number: str | None
    is_active: bool
    is_verified: bool
    account_status: AccountStatus
    roles: list[str]
    order_count: int = 0
    ticket_count: int = 0
    created_at: datetime
    updated_at: datetime


class AdminCustomerListResponse(BaseModel):
    """Paginated customer/user directory response."""

    items: list[AdminCustomerSummaryResponse]
    total: int
    limit: int
    offset: int
    has_more: bool


class AdminCustomerDetailResponse(AdminCustomerSummaryResponse):
    """Detailed customer view with order summary, support summary, and audit history."""

    status_reason: str | None = None
    status_changed_at: datetime | None = None
    status_changed_by: uuid.UUID | None = None
    order_summary: CustomerOrderSummary
    support_summary: CustomerSupportSummary
    status_history: list[AccountStatusHistoryResponse] = Field(default_factory=list)


CustomerSortBy = Literal["created_at", "name", "email"]
SortOrder = Literal["asc", "desc"]
