"""Create product_reviews, review_images, review_helpful_votes, review_reports, history.

Revision ID: 0010_reviews_tables
Revises: 0009_returns_refunds_tables
Create Date: 2026-12-16 10:00:00+00:00
"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0010_reviews_tables"
down_revision: str | Sequence[str] | None = "0009_returns_refunds_tables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ROLE_NS = uuid.UUID("7f3d5c0a-4a62-4e8e-9b2a-110000000001")
_PERM_NS = uuid.UUID("7f3d5c0a-4a62-4e8e-9b2a-110000000002")


def upgrade() -> None:
    """Create review tables, constraints, indexes, and seed review permissions."""
    op.create_table(
        "product_reviews",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("product_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("order_item_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("comment", sa.Text(), nullable=False),
        sa.Column(
            "is_verified_purchase",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "moderation_status",
            sa.String(length=24),
            server_default=sa.text("'pending'"),
            nullable=False,
        ),
        sa.Column(
            "is_visible",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "helpful_count",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "unhelpful_count",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "reported_count",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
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
            "rating >= 1 AND rating <= 5",
            name=op.f("ck_product_reviews_rating_range"),
        ),
        sa.CheckConstraint(
            "helpful_count >= 0 AND unhelpful_count >= 0 AND reported_count >= 0",
            name=op.f("ck_product_reviews_counts_non_negative"),
        ),
        sa.CheckConstraint(
            "moderation_status IN ('pending', 'approved', 'rejected', 'hidden')",
            name=op.f("ck_product_reviews_valid_moderation_status"),
        ),
        sa.ForeignKeyConstraint(
            ["order_item_id"],
            ["order_items.id"],
            name=op.f("fk_product_reviews_order_item_id_order_items"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["product_id"],
            ["products.id"],
            name=op.f("fk_product_reviews_product_id_products"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_product_reviews_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_product_reviews")),
    )
    op.create_index(
        op.f("ix_product_reviews_is_deleted"),
        "product_reviews",
        ["is_deleted"],
        unique=False,
    )
    op.create_index(
        op.f("ix_product_reviews_is_visible"),
        "product_reviews",
        ["is_visible"],
        unique=False,
    )
    op.create_index(
        op.f("ix_product_reviews_moderation_status"),
        "product_reviews",
        ["moderation_status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_product_reviews_order_item_id"),
        "product_reviews",
        ["order_item_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_product_reviews_product_id"),
        "product_reviews",
        ["product_id"],
        unique=False,
    )
    op.create_index(
        "ix_product_reviews_product_public",
        "product_reviews",
        ["product_id", "moderation_status", "is_visible", "is_deleted"],
        unique=False,
    )
    op.create_index(
        op.f("ix_product_reviews_user_id"),
        "product_reviews",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        "uq_product_reviews_user_product_active",
        "product_reviews",
        ["user_id", "product_id"],
        unique=True,
        postgresql_where=sa.text("is_deleted = false"),
    )

    op.create_table(
        "review_images",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("review_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("image_url", sa.String(length=512), nullable=False),
        sa.Column("storage_key", sa.String(length=255), nullable=True),
        sa.Column("alt_text", sa.String(length=255), nullable=True),
        sa.Column("file_size_bytes", sa.Integer(), nullable=True),
        sa.Column(
            "display_order",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["review_id"],
            ["product_reviews.id"],
            name=op.f("fk_review_images_review_id_product_reviews"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_review_images")),
    )
    op.create_index(
        op.f("ix_review_images_review_id"),
        "review_images",
        ["review_id"],
        unique=False,
    )

    op.create_table(
        "review_helpful_votes",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("review_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("vote_type", sa.String(length=16), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "vote_type IN ('helpful', 'unhelpful')",
            name=op.f("ck_review_helpful_votes_valid_vote_type"),
        ),
        sa.ForeignKeyConstraint(
            ["review_id"],
            ["product_reviews.id"],
            name=op.f("fk_review_helpful_votes_review_id_product_reviews"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_review_helpful_votes_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_review_helpful_votes")),
        sa.UniqueConstraint(
            "review_id",
            "user_id",
            name="uq_review_helpful_votes_review_user",
        ),
    )
    op.create_index(
        op.f("ix_review_helpful_votes_review_id"),
        "review_helpful_votes",
        ["review_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_review_helpful_votes_user_id"),
        "review_helpful_votes",
        ["user_id"],
        unique=False,
    )

    op.create_table(
        "review_reports",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("review_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("reported_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("reason", sa.String(length=32), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "status",
            sa.String(length=24),
            server_default=sa.text("'pending'"),
            nullable=False,
        ),
        sa.Column("reviewed_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolution_notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "reason IN ('spam', 'abusive_content', 'fake_review', 'irrelevant', "
            "'inappropriate_image', 'other')",
            name=op.f("ck_review_reports_valid_reason"),
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'reviewed', 'dismissed', 'action_taken')",
            name=op.f("ck_review_reports_valid_status"),
        ),
        sa.ForeignKeyConstraint(
            ["reported_by"],
            ["users.id"],
            name=op.f("fk_review_reports_reported_by_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["review_id"],
            ["product_reviews.id"],
            name=op.f("fk_review_reports_review_id_product_reviews"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by"],
            ["users.id"],
            name=op.f("fk_review_reports_reviewed_by_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_review_reports")),
    )
    op.create_index(
        op.f("ix_review_reports_created_at"),
        "review_reports",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_review_reports_reported_by"),
        "review_reports",
        ["reported_by"],
        unique=False,
    )
    op.create_index(
        op.f("ix_review_reports_review_id"),
        "review_reports",
        ["review_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_review_reports_status"),
        "review_reports",
        ["status"],
        unique=False,
    )
    op.create_index(
        "uq_review_reports_pending_user",
        "review_reports",
        ["review_id", "reported_by"],
        unique=True,
        postgresql_where=sa.text("status = 'pending'"),
    )

    op.create_table(
        "review_moderation_history",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("review_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("previous_status", sa.String(length=24), nullable=True),
        sa.Column("new_status", sa.String(length=24), nullable=False),
        sa.Column("reason", sa.String(length=255), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("changed_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["changed_by"],
            ["users.id"],
            name=op.f("fk_review_moderation_history_changed_by_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["review_id"],
            ["product_reviews.id"],
            name=op.f("fk_review_moderation_history_review_id_product_reviews"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_review_moderation_history")),
    )
    op.create_index(
        op.f("ix_review_moderation_history_created_at"),
        "review_moderation_history",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_review_moderation_history_review_id"),
        "review_moderation_history",
        ["review_id"],
        unique=False,
    )

    permissions_table = sa.table(
        "permissions",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("name", sa.String()),
        sa.column("description", sa.String()),
    )
    role_permissions_table = sa.table(
        "role_permissions",
        sa.column("role_id", postgresql.UUID(as_uuid=True)),
        sa.column("permission_id", postgresql.UUID(as_uuid=True)),
    )

    rev_read_id = uuid.uuid5(_PERM_NS, "reviews:read")
    rev_mod_id = uuid.uuid5(_PERM_NS, "reviews:moderate")
    admin_role_id = uuid.uuid5(_ROLE_NS, "admin")
    support_role_id = uuid.uuid5(_ROLE_NS, "support_agent")

    op.bulk_insert(
        permissions_table,
        [
            {
                "id": rev_read_id,
                "name": "reviews:read",
                "description": "Read all reviews, moderation history, and review reports",
            },
            {
                "id": rev_mod_id,
                "name": "reviews:moderate",
                "description": "Approve, reject, hide, restore reviews and resolve reports",
            },
        ],
    )
    op.bulk_insert(
        role_permissions_table,
        [
            {"role_id": admin_role_id, "permission_id": rev_read_id},
            {"role_id": admin_role_id, "permission_id": rev_mod_id},
            {"role_id": support_role_id, "permission_id": rev_read_id},
        ],
    )


def downgrade() -> None:
    """Remove review permissions and drop review tables."""
    op.execute(
        sa.text(
            "DELETE FROM permissions WHERE name IN ('reviews:read', 'reviews:moderate')"
        )
    )
    op.drop_index(
        op.f("ix_review_moderation_history_review_id"),
        table_name="review_moderation_history",
    )
    op.drop_index(
        op.f("ix_review_moderation_history_created_at"),
        table_name="review_moderation_history",
    )
    op.drop_table("review_moderation_history")

    op.drop_index(
        "uq_review_reports_pending_user",
        table_name="review_reports",
        postgresql_where=sa.text("status = 'pending'"),
    )
    op.drop_index(op.f("ix_review_reports_status"), table_name="review_reports")
    op.drop_index(op.f("ix_review_reports_review_id"), table_name="review_reports")
    op.drop_index(op.f("ix_review_reports_reported_by"), table_name="review_reports")
    op.drop_index(op.f("ix_review_reports_created_at"), table_name="review_reports")
    op.drop_table("review_reports")

    op.drop_index(
        op.f("ix_review_helpful_votes_user_id"),
        table_name="review_helpful_votes",
    )
    op.drop_index(
        op.f("ix_review_helpful_votes_review_id"),
        table_name="review_helpful_votes",
    )
    op.drop_table("review_helpful_votes")

    op.drop_index(op.f("ix_review_images_review_id"), table_name="review_images")
    op.drop_table("review_images")

    op.drop_index(
        "uq_product_reviews_user_product_active",
        table_name="product_reviews",
        postgresql_where=sa.text("is_deleted = false"),
    )
    op.drop_index(op.f("ix_product_reviews_user_id"), table_name="product_reviews")
    op.drop_index("ix_product_reviews_product_public", table_name="product_reviews")
    op.drop_index(op.f("ix_product_reviews_product_id"), table_name="product_reviews")
    op.drop_index(op.f("ix_product_reviews_order_item_id"), table_name="product_reviews")
    op.drop_index(
        op.f("ix_product_reviews_moderation_status"),
        table_name="product_reviews",
    )
    op.drop_index(op.f("ix_product_reviews_is_visible"), table_name="product_reviews")
    op.drop_index(op.f("ix_product_reviews_is_deleted"), table_name="product_reviews")
    op.drop_table("product_reviews")
