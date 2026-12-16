"""Create return_policies, return_requests, return_items, return_status_history, refunds.

Revision ID: 0009_returns_refunds_tables
Revises: 0008_shipping_tables
Create Date: 2026-12-16 09:00:00+00:00
"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0009_returns_refunds_tables"
down_revision: str | Sequence[str] | None = "0008_shipping_tables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ROLE_NS = uuid.UUID("7f3d5c0a-4a62-4e8e-9b2a-110000000001")
_PERM_NS = uuid.UUID("7f3d5c0a-4a62-4e8e-9b2a-110000000002")
_POLICY_NS = uuid.UUID("7f3d5c0a-4a62-4e8e-9b2a-110000000004")


def upgrade() -> None:
    """Create returns and refunds tables, seed default policy and RBAC permissions."""
    op.create_table(
        "return_policies",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "return_window_days",
            sa.Integer(),
            server_default=sa.text("30"),
            nullable=False,
        ),
        sa.Column(
            "eligible_order_statuses",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[\"delivered\"]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "non_returnable_category_slugs",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "non_returnable_product_metadata_keys",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[\"non_returnable\"]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "allowed_reasons",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "allow_partial_returns",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column("max_return_quantity_per_item", sa.Integer(), nullable=True),
        sa.Column(
            "refund_shipping_on_defective",
            sa.Boolean(),
            server_default=sa.text("true"),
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
            "return_window_days > 0",
            name=op.f("ck_return_policies_return_window_positive"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_return_policies")),
        sa.UniqueConstraint("code", name=op.f("uq_return_policies_code")),
    )
    op.create_index(op.f("ix_return_policies_code"), "return_policies", ["code"], unique=True)

    op.create_table(
        "return_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("return_number", sa.String(length=64), nullable=False),
        sa.Column("order_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "status",
            sa.String(length=32),
            server_default=sa.text("'requested'"),
            nullable=False,
        ),
        sa.Column("return_reason", sa.String(length=32), nullable=False),
        sa.Column("customer_description", sa.Text(), nullable=True),
        sa.Column("return_carrier_code", sa.String(length=32), nullable=True),
        sa.Column("return_tracking_number", sa.String(length=128), nullable=True),
        sa.Column("return_shipment_reference", sa.String(length=128), nullable=True),
        sa.Column(
            "requested_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("inspected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejection_reason", sa.String(length=500), nullable=True),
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
            "status IN ('requested', 'approved', 'rejected', 'in_transit', "
            "'received', 'inspecting', 'approved_for_refund', 'partially_completed', "
            "'completed', 'cancelled')",
            name=op.f("ck_return_requests_valid_status"),
        ),
        sa.CheckConstraint(
            "return_reason IN ('defective', 'damaged', 'wrong_item', 'missing_item', "
            "'size_or_fit', 'not_as_described', 'changed_mind', 'other')",
            name=op.f("ck_return_requests_valid_return_reason"),
        ),
        sa.ForeignKeyConstraint(
            ["order_id"],
            ["orders.id"],
            name=op.f("fk_return_requests_order_id_orders"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_return_requests_user_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_return_requests")),
        sa.UniqueConstraint("return_number", name=op.f("uq_return_requests_return_number")),
    )
    op.create_index(
        op.f("ix_return_requests_order_id"),
        "return_requests",
        ["order_id"],
        unique=False,
    )
    op.create_index(
        "ix_return_requests_order_status",
        "return_requests",
        ["order_id", "status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_return_requests_return_number"),
        "return_requests",
        ["return_number"],
        unique=True,
    )
    op.create_index(
        op.f("ix_return_requests_return_tracking_number"),
        "return_requests",
        ["return_tracking_number"],
        unique=False,
    )
    op.create_index(
        op.f("ix_return_requests_status"),
        "return_requests",
        ["status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_return_requests_user_id"),
        "return_requests",
        ["user_id"],
        unique=False,
    )

    op.create_table(
        "return_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("return_request_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("order_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("quantity_requested", sa.Integer(), nullable=False),
        sa.Column(
            "quantity_approved",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "quantity_received",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "quantity_accepted",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "quantity_rejected",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "quantity_restocked",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column("condition", sa.String(length=32), nullable=True),
        sa.Column("inspection_notes", sa.Text(), nullable=True),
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
            "quantity_requested > 0 AND quantity_approved >= 0 "
            "AND quantity_received >= 0 AND quantity_accepted >= 0 "
            "AND quantity_rejected >= 0 AND quantity_restocked >= 0",
            name=op.f("ck_return_items_quantities_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["order_item_id"],
            ["order_items.id"],
            name=op.f("fk_return_items_order_item_id_order_items"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["return_request_id"],
            ["return_requests.id"],
            name=op.f("fk_return_items_return_request_id_return_requests"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_return_items")),
        sa.UniqueConstraint(
            "return_request_id",
            "order_item_id",
            name="uq_return_items_request_order_item",
        ),
    )
    op.create_index(
        op.f("ix_return_items_order_item_id"),
        "return_items",
        ["order_item_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_return_items_return_request_id"),
        "return_items",
        ["return_request_id"],
        unique=False,
    )

    op.create_table(
        "return_status_history",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("return_request_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("previous_status", sa.String(length=32), nullable=True),
        sa.Column("new_status", sa.String(length=32), nullable=False),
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
            name=op.f("fk_return_status_history_changed_by_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["return_request_id"],
            ["return_requests.id"],
            name=op.f("fk_return_status_history_return_request_id_return_requests"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_return_status_history")),
    )
    op.create_index(
        op.f("ix_return_status_history_created_at"),
        "return_status_history",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_return_status_history_return_request_id"),
        "return_status_history",
        ["return_request_id"],
        unique=False,
    )

    op.create_table(
        "refunds",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("refund_number", sa.String(length=64), nullable=False),
        sa.Column("order_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("payment_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("return_request_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("provider_refund_id", sa.String(length=128), nullable=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("request_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column(
            "status",
            sa.String(length=24),
            server_default=sa.text("'pending'"),
            nullable=False,
        ),
        sa.Column("reason", sa.String(length=255), nullable=False),
        sa.Column("failure_code", sa.String(length=64), nullable=True),
        sa.Column("failure_message", sa.Text(), nullable=True),
        sa.Column(
            "requested_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.CheckConstraint("amount > 0", name=op.f("ck_refunds_amount_positive")),
        sa.CheckConstraint(
            "status IN ('pending', 'processing', 'succeeded', 'failed', 'cancelled')",
            name=op.f("ck_refunds_valid_status"),
        ),
        sa.ForeignKeyConstraint(
            ["order_id"],
            ["orders.id"],
            name=op.f("fk_refunds_order_id_orders"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["payment_id"],
            ["payments.id"],
            name=op.f("fk_refunds_payment_id_payments"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["return_request_id"],
            ["return_requests.id"],
            name=op.f("fk_refunds_return_request_id_return_requests"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_refunds_user_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_refunds")),
        sa.UniqueConstraint(
            "order_id",
            "provider",
            "idempotency_key",
            name="uq_refunds_order_provider_idempotency",
        ),
    )
    op.create_index(op.f("ix_refunds_order_id"), "refunds", ["order_id"], unique=False)
    op.create_index(op.f("ix_refunds_payment_id"), "refunds", ["payment_id"], unique=False)
    op.create_index(op.f("ix_refunds_provider"), "refunds", ["provider"], unique=False)
    op.create_index(
        op.f("ix_refunds_provider_refund_id"),
        "refunds",
        ["provider_refund_id"],
        unique=False,
    )
    op.create_index(op.f("ix_refunds_refund_number"), "refunds", ["refund_number"], unique=True)
    op.create_index(
        op.f("ix_refunds_return_request_id"),
        "refunds",
        ["return_request_id"],
        unique=False,
    )
    op.create_index(op.f("ix_refunds_status"), "refunds", ["status"], unique=False)
    op.create_index(op.f("ix_refunds_user_id"), "refunds", ["user_id"], unique=False)
    op.create_index(
        "uq_refunds_provider_refund_id",
        "refunds",
        ["provider", "provider_refund_id"],
        unique=True,
        postgresql_where=sa.text("provider_refund_id IS NOT NULL"),
    )

    op.create_table(
        "refund_transactions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("refund_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("provider_transaction_id", sa.String(length=128), nullable=True),
        sa.Column("transaction_type", sa.String(length=32), nullable=False),
        sa.Column("amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("provider_reference", sa.String(length=255), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "amount >= 0",
            name=op.f("ck_refund_transactions_amount_non_negative"),
        ),
        sa.CheckConstraint(
            "transaction_type IN ('refund_requested', 'refund_processing', "
            "'refund_succeeded', 'refund_failed', 'refund_cancelled')",
            name=op.f("ck_refund_transactions_valid_transaction_type"),
        ),
        sa.ForeignKeyConstraint(
            ["refund_id"],
            ["refunds.id"],
            name=op.f("fk_refund_transactions_refund_id_refunds"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_refund_transactions")),
    )
    op.create_index(
        op.f("ix_refund_transactions_created_at"),
        "refund_transactions",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_refund_transactions_provider_transaction_id"),
        "refund_transactions",
        ["provider_transaction_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_refund_transactions_refund_id"),
        "refund_transactions",
        ["refund_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_refund_transactions_transaction_type"),
        "refund_transactions",
        ["transaction_type"],
        unique=False,
    )
    op.create_index(
        "uq_refund_transactions_provider_tx",
        "refund_transactions",
        ["refund_id", "provider_transaction_id"],
        unique=True,
        postgresql_where=sa.text("provider_transaction_id IS NOT NULL"),
    )

    policies_table = sa.table(
        "return_policies",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("code", sa.String()),
        sa.column("name", sa.String()),
        sa.column("is_active", sa.Boolean()),
        sa.column("return_window_days", sa.Integer()),
        sa.column("eligible_order_statuses", postgresql.JSONB(astext_type=sa.Text())),
        sa.column("non_returnable_category_slugs", postgresql.JSONB(astext_type=sa.Text())),
        sa.column("non_returnable_product_metadata_keys", postgresql.JSONB(astext_type=sa.Text())),
        sa.column("allowed_reasons", postgresql.JSONB(astext_type=sa.Text())),
        sa.column("allow_partial_returns", sa.Boolean()),
        sa.column("refund_shipping_on_defective", sa.Boolean()),
    )
    op.bulk_insert(
        policies_table,
        [
            {
                "id": uuid.uuid5(_POLICY_NS, "default"),
                "code": "default",
                "name": "Standard 30-Day Return Policy",
                "is_active": True,
                "return_window_days": 30,
                "eligible_order_statuses": ["delivered"],
                "non_returnable_category_slugs": [],
                "non_returnable_product_metadata_keys": ["non_returnable"],
                "allowed_reasons": [
                    "defective",
                    "damaged",
                    "wrong_item",
                    "missing_item",
                    "size_or_fit",
                    "not_as_described",
                    "changed_mind",
                    "other",
                ],
                "allow_partial_returns": True,
                "refund_shipping_on_defective": True,
            }
        ],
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

    ret_read_id = uuid.uuid5(_PERM_NS, "returns:read")
    ret_manage_id = uuid.uuid5(_PERM_NS, "returns:manage")
    ref_read_id = uuid.uuid5(_PERM_NS, "refunds:read")
    ref_issue_id = uuid.uuid5(_PERM_NS, "refunds:issue")
    admin_role_id = uuid.uuid5(_ROLE_NS, "admin")
    support_role_id = uuid.uuid5(_ROLE_NS, "support_agent")

    op.bulk_insert(
        permissions_table,
        [
            {
                "id": ret_read_id,
                "name": "returns:read",
                "description": "Read return requests, items, and inspection history",
            },
            {
                "id": ret_manage_id,
                "name": "returns:manage",
                "description": "Approve, reject, receive, inspect, and complete returns",
            },
            {
                "id": ref_read_id,
                "name": "refunds:read",
                "description": "Read refund records and refund transaction history",
            },
            {
                "id": ref_issue_id,
                "name": "refunds:issue",
                "description": "Issue financial refunds through payment providers",
            },
        ],
    )
    op.bulk_insert(
        role_permissions_table,
        [
            {"role_id": admin_role_id, "permission_id": ret_read_id},
            {"role_id": admin_role_id, "permission_id": ret_manage_id},
            {"role_id": admin_role_id, "permission_id": ref_read_id},
            {"role_id": admin_role_id, "permission_id": ref_issue_id},
            {"role_id": support_role_id, "permission_id": ret_read_id},
            {"role_id": support_role_id, "permission_id": ref_read_id},
        ],
    )


def downgrade() -> None:
    """Remove returns/refunds permissions and drop returns/refunds tables."""
    op.execute(
        sa.text(
            "DELETE FROM permissions WHERE name IN "
            "('returns:read', 'returns:manage', 'refunds:read', 'refunds:issue')"
        )
    )
    op.drop_index(
        "uq_refund_transactions_provider_tx",
        table_name="refund_transactions",
        postgresql_where=sa.text("provider_transaction_id IS NOT NULL"),
    )
    op.drop_index(
        op.f("ix_refund_transactions_transaction_type"),
        table_name="refund_transactions",
    )
    op.drop_index(op.f("ix_refund_transactions_refund_id"), table_name="refund_transactions")
    op.drop_index(
        op.f("ix_refund_transactions_provider_transaction_id"),
        table_name="refund_transactions",
    )
    op.drop_index(op.f("ix_refund_transactions_created_at"), table_name="refund_transactions")
    op.drop_table("refund_transactions")

    op.drop_index(
        "uq_refunds_provider_refund_id",
        table_name="refunds",
        postgresql_where=sa.text("provider_refund_id IS NOT NULL"),
    )
    op.drop_index(op.f("ix_refunds_user_id"), table_name="refunds")
    op.drop_index(op.f("ix_refunds_status"), table_name="refunds")
    op.drop_index(op.f("ix_refunds_return_request_id"), table_name="refunds")
    op.drop_index(op.f("ix_refunds_refund_number"), table_name="refunds")
    op.drop_index(op.f("ix_refunds_provider_refund_id"), table_name="refunds")
    op.drop_index(op.f("ix_refunds_provider"), table_name="refunds")
    op.drop_index(op.f("ix_refunds_payment_id"), table_name="refunds")
    op.drop_index(op.f("ix_refunds_order_id"), table_name="refunds")
    op.drop_table("refunds")

    op.drop_index(
        op.f("ix_return_status_history_return_request_id"),
        table_name="return_status_history",
    )
    op.drop_index(
        op.f("ix_return_status_history_created_at"),
        table_name="return_status_history",
    )
    op.drop_table("return_status_history")

    op.drop_index(op.f("ix_return_items_return_request_id"), table_name="return_items")
    op.drop_index(op.f("ix_return_items_order_item_id"), table_name="return_items")
    op.drop_table("return_items")

    op.drop_index(op.f("ix_return_requests_user_id"), table_name="return_requests")
    op.drop_index(op.f("ix_return_requests_status"), table_name="return_requests")
    op.drop_index(
        op.f("ix_return_requests_return_tracking_number"),
        table_name="return_requests",
    )
    op.drop_index(op.f("ix_return_requests_return_number"), table_name="return_requests")
    op.drop_index("ix_return_requests_order_status", table_name="return_requests")
    op.drop_index(op.f("ix_return_requests_order_id"), table_name="return_requests")
    op.drop_table("return_requests")

    op.drop_index(op.f("ix_return_policies_code"), table_name="return_policies")
    op.drop_table("return_policies")
