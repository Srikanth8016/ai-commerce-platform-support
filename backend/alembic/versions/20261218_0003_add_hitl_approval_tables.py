"""Add ai_approval_requests and ai_approval_history tables for Phase 8.9."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261218_0003_hitl"
down_revision = "20261218_0002_mem"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ai_approval_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("request_id", sa.String(length=128), nullable=False),
        sa.Column("operation_type", sa.String(length=64), nullable=False),
        sa.Column("requested_action", sa.String(length=128), nullable=False),
        sa.Column("requesting_agent", sa.String(length=64), nullable=False),
        sa.Column("requesting_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("customer_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("related_entity_type", sa.String(length=32), nullable=True),
        sa.Column("related_entity_ref", sa.String(length=128), nullable=True),
        sa.Column("risk_level", sa.String(length=32), nullable=False),
        sa.Column(
            "payload_summary",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("request_fingerprint", sa.String(length=64), nullable=False),
        sa.Column(
            "status",
            sa.String(length=32),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("required_permission", sa.String(length=64), nullable=False),
        sa.Column("assigned_reviewer_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reviewer_decision", sa.String(length=32), nullable=True),
        sa.Column("reviewer_comments", sa.Text(), nullable=True),
        sa.Column("policy_applied", sa.String(length=64), nullable=False),
        sa.Column("thread_id", sa.String(length=128), nullable=True),
        sa.Column(
            "checkpoint_state",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("trace_id", sa.String(length=64), nullable=True),
        sa.Column("correlation_id", sa.String(length=64), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("execution_result_ref", sa.String(length=128), nullable=True),
        sa.Column("failure_category", sa.String(length=64), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'assigned', 'approved', 'rejected', "
            "'changes_requested', 'expired', 'cancelled', 'executing', "
            "'completed', 'execution_failed')",
            name="valid_ai_approval_status",
        ),
        sa.ForeignKeyConstraint(
            ["assigned_reviewer_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["requesting_user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("request_id"),
    )
    op.create_index(
        "ix_ai_approval_requests_operation_type",
        "ai_approval_requests",
        ["operation_type"],
    )
    op.create_index(
        "ix_ai_approval_requests_customer_id",
        "ai_approval_requests",
        ["customer_id"],
    )
    op.create_index(
        "ix_ai_approvals_status_expires",
        "ai_approval_requests",
        ["status", "expires_at"],
    )
    op.create_index(
        "ix_ai_approvals_thread_id",
        "ai_approval_requests",
        ["thread_id"],
    )

    op.create_table(
        "ai_approval_history",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("approval_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("actor_type", sa.String(length=32), nullable=False),
        sa.Column("previous_status", sa.String(length=32), nullable=False),
        sa.Column("new_status", sa.String(length=32), nullable=False),
        sa.Column("decision", sa.String(length=32), nullable=True),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["approval_id"], ["ai_approval_requests.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_ai_approval_history_approval_id",
        "ai_approval_history",
        ["approval_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_ai_approval_history_approval_id", table_name="ai_approval_history")
    op.drop_table("ai_approval_history")
    op.drop_index("ix_ai_approvals_thread_id", table_name="ai_approval_requests")
    op.drop_index("ix_ai_approvals_status_expires", table_name="ai_approval_requests")
    op.drop_index("ix_ai_approval_requests_customer_id", table_name="ai_approval_requests")
    op.drop_index("ix_ai_approval_requests_operation_type", table_name="ai_approval_requests")
    op.drop_table("ai_approval_requests")
