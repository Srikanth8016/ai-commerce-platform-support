"""Create inventory, inventory_transactions, and inventory_reservations tables.

Revision ID: 0004_inventory_tables
Revises: 0003_product_category_tables
Create Date: 2026-12-16 04:00:00+00:00
"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0004_inventory_tables"
down_revision: str | Sequence[str] | None = "0003_product_category_tables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ROLE_NS = uuid.UUID("7f3d5c0a-4a62-4e8e-9b2a-110000000001")
_PERM_NS = uuid.UUID("7f3d5c0a-4a62-4e8e-9b2a-110000000002")


def upgrade() -> None:
    """Create inventory tables, constraints, indexes, and seed inventory permissions."""
    op.create_table(
        "inventory",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("product_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("variant_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "warehouse_code",
            sa.String(length=64),
            server_default=sa.text("'DEFAULT'"),
            nullable=False,
        ),
        sa.Column(
            "on_hand_quantity",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "reserved_quantity",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "reorder_level",
            sa.Integer(),
            server_default=sa.text("10"),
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
            "on_hand_quantity >= 0",
            name=op.f("ck_inventory_on_hand_non_negative"),
        ),
        sa.CheckConstraint(
            "reserved_quantity >= 0",
            name=op.f("ck_inventory_reserved_non_negative"),
        ),
        sa.CheckConstraint(
            "reorder_level >= 0",
            name=op.f("ck_inventory_reorder_level_non_negative"),
        ),
        sa.CheckConstraint(
            "reserved_quantity <= on_hand_quantity",
            name=op.f("ck_inventory_reserved_lte_on_hand"),
        ),
        sa.ForeignKeyConstraint(
            ["product_id"],
            ["products.id"],
            name=op.f("fk_inventory_product_id_products"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["variant_id"],
            ["product_variants.id"],
            name=op.f("fk_inventory_variant_id_product_variants"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_inventory")),
    )
    op.create_index(op.f("ix_inventory_product_id"), "inventory", ["product_id"], unique=False)
    op.create_index(op.f("ix_inventory_variant_id"), "inventory", ["variant_id"], unique=False)
    op.create_index(
        op.f("ix_inventory_warehouse_code"),
        "inventory",
        ["warehouse_code"],
        unique=False,
    )
    op.create_index(
        "uq_inventory_product_warehouse_no_variant",
        "inventory",
        ["product_id", "warehouse_code"],
        unique=True,
        postgresql_where=sa.text("variant_id IS NULL"),
    )
    op.create_index(
        "uq_inventory_product_variant_warehouse",
        "inventory",
        ["product_id", "variant_id", "warehouse_code"],
        unique=True,
        postgresql_where=sa.text("variant_id IS NOT NULL"),
    )

    op.create_table(
        "inventory_transactions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("inventory_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("transaction_type", sa.String(length=32), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("reference_type", sa.String(length=64), nullable=True),
        sa.Column("reference_id", sa.String(length=128), nullable=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("reason", sa.String(length=255), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("performed_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "quantity > 0",
            name=op.f("ck_inventory_transactions_quantity_positive"),
        ),
        sa.ForeignKeyConstraint(
            ["inventory_id"],
            ["inventory.id"],
            name=op.f("fk_inventory_transactions_inventory_id_inventory"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["performed_by"],
            ["users.id"],
            name=op.f("fk_inventory_transactions_performed_by_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_inventory_transactions")),
    )
    op.create_index(
        op.f("ix_inventory_transactions_created_at"),
        "inventory_transactions",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_inventory_transactions_idempotency_key"),
        "inventory_transactions",
        ["idempotency_key"],
        unique=True,
    )
    op.create_index(
        op.f("ix_inventory_transactions_inventory_id"),
        "inventory_transactions",
        ["inventory_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_inventory_transactions_reference_id"),
        "inventory_transactions",
        ["reference_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_inventory_transactions_transaction_type"),
        "inventory_transactions",
        ["transaction_type"],
        unique=False,
    )

    op.create_table(
        "inventory_reservations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("inventory_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("order_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reservation_reference", sa.String(length=128), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            sa.String(length=24),
            server_default=sa.text("'active'"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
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
            "quantity > 0",
            name=op.f("ck_inventory_reservations_quantity_positive"),
        ),
        sa.CheckConstraint(
            "status IN ('active', 'confirmed', 'released', 'expired', 'cancelled')",
            name=op.f("ck_inventory_reservations_valid_status"),
        ),
        sa.ForeignKeyConstraint(
            ["inventory_id"],
            ["inventory.id"],
            name=op.f("fk_inventory_reservations_inventory_id_inventory"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_inventory_reservations")),
    )
    op.create_index(
        op.f("ix_inventory_reservations_expires_at"),
        "inventory_reservations",
        ["expires_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_inventory_reservations_inventory_id"),
        "inventory_reservations",
        ["inventory_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_inventory_reservations_order_id"),
        "inventory_reservations",
        ["order_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_inventory_reservations_reservation_reference"),
        "inventory_reservations",
        ["reservation_reference"],
        unique=False,
    )
    op.create_index(
        op.f("ix_inventory_reservations_status"),
        "inventory_reservations",
        ["status"],
        unique=False,
    )
    op.create_index(
        "uq_inventory_reservations_active_ref",
        "inventory_reservations",
        ["inventory_id", "reservation_reference"],
        unique=True,
        postgresql_where=sa.text("status = 'active'"),
    )

    _seed_inventory_permissions()


def _seed_inventory_permissions() -> None:
    permissions_table = sa.table(
        "permissions",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("name", sa.String),
        sa.column("description", sa.String),
    )
    role_permissions_table = sa.table(
        "role_permissions",
        sa.column("role_id", postgresql.UUID(as_uuid=True)),
        sa.column("permission_id", postgresql.UUID(as_uuid=True)),
    )

    admin_role_id = uuid.uuid5(_ROLE_NS, "admin")
    inv_read_id = uuid.uuid5(_PERM_NS, "inventory:read")
    inv_manage_id = uuid.uuid5(_PERM_NS, "inventory:manage")

    op.bulk_insert(
        permissions_table,
        [
            {
                "id": inv_read_id,
                "name": "inventory:read",
                "description": "Read inventory levels, reservations, and stock reports",
            },
            {
                "id": inv_manage_id,
                "name": "inventory:manage",
                "description": "Manage inventory records and stock mutations",
            },
        ],
    )
    op.bulk_insert(
        role_permissions_table,
        [
            {"role_id": admin_role_id, "permission_id": inv_read_id},
            {"role_id": admin_role_id, "permission_id": inv_manage_id},
        ],
    )


def downgrade() -> None:
    """Drop inventory tables and seeded inventory permissions."""
    inv_read_id = uuid.uuid5(_PERM_NS, "inventory:read")
    inv_manage_id = uuid.uuid5(_PERM_NS, "inventory:manage")
    op.execute(
        sa.text(
            "DELETE FROM role_permissions WHERE permission_id IN (:p1, :p2)"
        ).bindparams(p1=inv_read_id, p2=inv_manage_id)
    )
    op.execute(
        sa.text("DELETE FROM permissions WHERE id IN (:p1, :p2)").bindparams(
            p1=inv_read_id, p2=inv_manage_id
        )
    )

    op.drop_index("uq_inventory_reservations_active_ref", table_name="inventory_reservations")
    op.drop_index(op.f("ix_inventory_reservations_status"), table_name="inventory_reservations")
    op.drop_index(
        op.f("ix_inventory_reservations_reservation_reference"),
        table_name="inventory_reservations",
    )
    op.drop_index(op.f("ix_inventory_reservations_order_id"), table_name="inventory_reservations")
    op.drop_index(
        op.f("ix_inventory_reservations_inventory_id"),
        table_name="inventory_reservations",
    )
    op.drop_index(
        op.f("ix_inventory_reservations_expires_at"),
        table_name="inventory_reservations",
    )
    op.drop_table("inventory_reservations")

    op.drop_index(
        op.f("ix_inventory_transactions_transaction_type"),
        table_name="inventory_transactions",
    )
    op.drop_index(
        op.f("ix_inventory_transactions_reference_id"),
        table_name="inventory_transactions",
    )
    op.drop_index(
        op.f("ix_inventory_transactions_inventory_id"),
        table_name="inventory_transactions",
    )
    op.drop_index(
        op.f("ix_inventory_transactions_idempotency_key"),
        table_name="inventory_transactions",
    )
    op.drop_index(
        op.f("ix_inventory_transactions_created_at"),
        table_name="inventory_transactions",
    )
    op.drop_table("inventory_transactions")

    op.drop_index("uq_inventory_product_variant_warehouse", table_name="inventory")
    op.drop_index("uq_inventory_product_warehouse_no_variant", table_name="inventory")
    op.drop_index(op.f("ix_inventory_warehouse_code"), table_name="inventory")
    op.drop_index(op.f("ix_inventory_variant_id"), table_name="inventory")
    op.drop_index(op.f("ix_inventory_product_id"), table_name="inventory")
    op.drop_table("inventory")
