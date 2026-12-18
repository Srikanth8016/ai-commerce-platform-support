"""Add ai_conversation_summaries and ai_customer_memories tables for Phase 8.4."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

revision = "20261218_0002_mem"
down_revision = "20261218_0001_rag"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ai_conversation_summaries",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("conversation_id", sa.String(length=64), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("summary_text", sa.Text(), nullable=False),
        sa.Column(
            "main_topics",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "resolved_issues",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "pending_issues",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "referenced_ids",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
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
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_ai_conv_summaries_conversation_id",
        "ai_conversation_summaries",
        ["conversation_id"],
    )
    op.create_index(
        "ix_ai_conv_summaries_user_id",
        "ai_conversation_summaries",
        ["user_id"],
    )
    op.create_index(
        "ix_ai_conv_summaries_user_conv",
        "ai_conversation_summaries",
        ["user_id", "conversation_id"],
    )

    op.create_table(
        "ai_customer_memories",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("conversation_id", sa.String(length=64), nullable=True),
        sa.Column("memory_type", sa.String(length=32), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column(
            "structured_value",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("source_reference", sa.String(length=128), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0.8"),
        sa.Column(
            "consent_status",
            sa.String(length=32),
            nullable=False,
            server_default="not_required",
        ),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("embedding", Vector(384), nullable=True),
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
            "memory_type IN ('short_term', 'summary', 'long_term', 'episodic')",
            name="valid_ai_memory_type",
        ),
        sa.CheckConstraint(
            "consent_status IN ('granted', 'not_required', 'revoked')",
            name="valid_ai_memory_consent",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_ai_customer_memories_user_id",
        "ai_customer_memories",
        ["user_id"],
    )
    op.create_index(
        "ix_ai_customer_memories_lookup",
        "ai_customer_memories",
        ["user_id", "memory_type", "category", "is_deleted"],
    )
    op.create_index(
        "ix_ai_customer_memories_expires_at",
        "ai_customer_memories",
        ["expires_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_ai_customer_memories_expires_at", table_name="ai_customer_memories")
    op.drop_index("ix_ai_customer_memories_lookup", table_name="ai_customer_memories")
    op.drop_index("ix_ai_customer_memories_user_id", table_name="ai_customer_memories")
    op.drop_table("ai_customer_memories")
    op.drop_index("ix_ai_conv_summaries_user_conv", table_name="ai_conversation_summaries")
    op.drop_index("ix_ai_conv_summaries_user_id", table_name="ai_conversation_summaries")
    op.drop_index("ix_ai_conv_summaries_conversation_id", table_name="ai_conversation_summaries")
    op.drop_table("ai_conversation_summaries")
