"""SQLAlchemy ORM models and state machine for HITL approvals and checkpoints."""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class HITLApprovalStatus(StrEnum):
    """Lifecycle states for human-in-the-loop approval requests."""

    PENDING = "pending"
    ASSIGNED = "assigned"
    APPROVED = "approved"
    REJECTED = "rejected"
    CHANGES_REQUESTED = "changes_requested"
    EXPIRED = "expired"
    CANCELLED = "cancelled"
    EXECUTING = "executing"
    COMPLETED = "completed"
    EXECUTION_FAILED = "execution_failed"


ALLOWED_APPROVAL_TRANSITIONS: dict[HITLApprovalStatus, frozenset[HITLApprovalStatus]] = {
    HITLApprovalStatus.PENDING: frozenset(
        {
            HITLApprovalStatus.ASSIGNED,
            HITLApprovalStatus.APPROVED,
            HITLApprovalStatus.REJECTED,
            HITLApprovalStatus.CHANGES_REQUESTED,
            HITLApprovalStatus.EXPIRED,
            HITLApprovalStatus.CANCELLED,
        }
    ),
    HITLApprovalStatus.ASSIGNED: frozenset(
        {
            HITLApprovalStatus.APPROVED,
            HITLApprovalStatus.REJECTED,
            HITLApprovalStatus.CHANGES_REQUESTED,
            HITLApprovalStatus.EXPIRED,
            HITLApprovalStatus.CANCELLED,
        }
    ),
    HITLApprovalStatus.CHANGES_REQUESTED: frozenset(
        {
            HITLApprovalStatus.PENDING,
            HITLApprovalStatus.CANCELLED,
            HITLApprovalStatus.EXPIRED,
        }
    ),
    HITLApprovalStatus.APPROVED: frozenset(
        {
            HITLApprovalStatus.EXECUTING,
            HITLApprovalStatus.EXPIRED,
            HITLApprovalStatus.CANCELLED,
        }
    ),
    HITLApprovalStatus.EXECUTING: frozenset(
        {
            HITLApprovalStatus.COMPLETED,
            HITLApprovalStatus.EXECUTION_FAILED,
        }
    ),
    HITLApprovalStatus.REJECTED: frozenset(),
    HITLApprovalStatus.EXPIRED: frozenset(),
    HITLApprovalStatus.CANCELLED: frozenset(),
    HITLApprovalStatus.COMPLETED: frozenset(),
    HITLApprovalStatus.EXECUTION_FAILED: frozenset(),
}


class HITLApprovalRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Persistent approval request and LangGraph pause/resume checkpoint."""

    __tablename__ = "ai_approval_requests"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'assigned', 'approved', 'rejected', "
            "'changes_requested', 'expired', 'cancelled', 'executing', "
            "'completed', 'execution_failed')",
            name="valid_ai_approval_status",
        ),
        Index("ix_ai_approvals_status_expires", "status", "expires_at"),
        Index("ix_ai_approvals_thread_id", "thread_id"),
    )

    request_id: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    operation_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    requested_action: Mapped[str] = mapped_column(String(128), nullable=False)
    requesting_agent: Mapped[str] = mapped_column(String(64), nullable=False)
    requesting_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    customer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True, index=True
    )
    related_entity_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    related_entity_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    risk_level: Mapped[str] = mapped_column(String(32), nullable=False)
    payload_summary: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    request_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=HITLApprovalStatus.PENDING.value
    )
    required_permission: Mapped[str] = mapped_column(String(64), nullable=False)
    assigned_reviewer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewer_decision: Mapped[str | None] = mapped_column(String(32), nullable=True)
    reviewer_comments: Mapped[str | None] = mapped_column(Text, nullable=True)
    policy_applied: Mapped[str] = mapped_column(String(64), nullable=False)
    thread_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    checkpoint_state: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    trace_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    correlation_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    decided_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    execution_result_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    failure_category: Mapped[str | None] = mapped_column(String(64), nullable=True)

    history: Mapped[list[HITLApprovalHistoryRecord]] = relationship(
        back_populates="approval",
        cascade="all, delete-orphan",
    )


class HITLApprovalHistoryRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable audit trail for every approval state transition."""

    __tablename__ = "ai_approval_history"

    approval_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("ai_approval_requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    actor_type: Mapped[str] = mapped_column(String(32), nullable=False)
    previous_status: Mapped[str] = mapped_column(String(32), nullable=False)
    new_status: Mapped[str] = mapped_column(String(32), nullable=False)
    decision: Mapped[str | None] = mapped_column(String(32), nullable=True)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)

    approval: Mapped[HITLApprovalRecord] = relationship(back_populates="history")
