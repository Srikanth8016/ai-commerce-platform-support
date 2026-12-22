"""Add Phase 9.1.1 user account status/audit and support operations extensions."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261221_0001_cust_sup"
down_revision = "20261218_0005_addresses"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "account_status",
            sa.String(length=24),
            server_default=sa.text("'active'"),
            nullable=False,
        ),
    )
    op.add_column(
        "users",
        sa.Column("status_reason", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column("status_changed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column(
            "status_changed_by", postgresql.UUID(as_uuid=True), nullable=True
        ),
    )
    op.create_index(
        "ix_users_account_status", "users", ["account_status"], unique=False
    )
    op.create_foreign_key(
        "fk_users_status_changed_by_users",
        "users",
        "users",
        ["status_changed_by"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_check_constraint(
        "valid_account_status",
        "users",
        "account_status IN ('active', 'suspended', 'deactivated')",
    )

    op.create_table(
        "user_account_status_history",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("previous_status", sa.String(length=24), nullable=True),
        sa.Column("new_status", sa.String(length=24), nullable=False),
        sa.Column("reason", sa.String(length=255), nullable=True),
        sa.Column("changed_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["changed_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_user_account_status_history_user_id",
        "user_account_status_history",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        "ix_user_account_status_history_created_at",
        "user_account_status_history",
        ["created_at"],
        unique=False,
    )

    op.add_column(
        "support_tickets",
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "support_tickets",
        sa.Column("escalated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "support_tickets",
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.add_column(
        "support_ticket_messages",
        sa.Column(
            "is_internal",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )

    op.add_column(
        "support_escalations",
        sa.Column("escalated_by", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_support_escalations_escalated_by_users",
        "support_escalations",
        "users",
        ["escalated_by"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "uq_support_escalations_ticket_open",
        "support_escalations",
        ["ticket_id"],
        unique=True,
        postgresql_where=sa.text("ticket_id IS NOT NULL AND status = 'open'"),
    )

    op.create_table(
        "support_ticket_audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("ticket_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("previous_status", sa.String(length=32), nullable=True),
        sa.Column("new_status", sa.String(length=32), nullable=True),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["ticket_id"], ["support_tickets.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_support_ticket_audit_logs_ticket_id",
        "support_ticket_audit_logs",
        ["ticket_id"],
        unique=False,
    )
    op.create_index(
        "ix_support_ticket_audit_logs_created_at",
        "support_ticket_audit_logs",
        ["created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_support_ticket_audit_logs_created_at",
        table_name="support_ticket_audit_logs",
    )
    op.drop_index(
        "ix_support_ticket_audit_logs_ticket_id",
        table_name="support_ticket_audit_logs",
    )
    op.drop_table("support_ticket_audit_logs")

    op.drop_index(
        "uq_support_escalations_ticket_open", table_name="support_escalations"
    )
    op.drop_constraint(
        "fk_support_escalations_escalated_by_users",
        "support_escalations",
        type_="foreignkey",
    )
    op.drop_column("support_escalations", "escalated_by")

    op.drop_column("support_ticket_messages", "is_internal")

    op.drop_column("support_tickets", "closed_at")
    op.drop_column("support_tickets", "escalated_at")
    op.drop_column("support_tickets", "resolved_at")

    op.drop_index(
        "ix_user_account_status_history_created_at",
        table_name="user_account_status_history",
    )
    op.drop_index(
        "ix_user_account_status_history_user_id",
        table_name="user_account_status_history",
    )
    op.drop_table("user_account_status_history")

    op.drop_constraint("valid_account_status", "users", type_="check")
    op.drop_constraint(
        "fk_users_status_changed_by_users", "users", type_="foreignkey"
    )
    op.drop_index("ix_users_account_status", table_name="users")
    op.drop_column("users", "status_changed_by")
    op.drop_column("users", "status_changed_at")
    op.drop_column("users", "status_reason")
    op.drop_column("users", "account_status")
