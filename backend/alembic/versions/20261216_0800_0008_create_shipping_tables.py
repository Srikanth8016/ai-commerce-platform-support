"""Create shipping tables and seed sandbox carrier and shipping permissions.

Revision ID: 0008_shipping_tables
Revises: 0007_payment_tables
Create Date: 2026-12-16 08:00:00+00:00
"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0008_shipping_tables"
down_revision: str | Sequence[str] | None = "0007_payment_tables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ROLE_NS = uuid.UUID("7f3d5c0a-4a62-4e8e-9b2a-110000000001")
_PERM_NS = uuid.UUID("7f3d5c0a-4a62-4e8e-9b2a-110000000002")
_CARRIER_NS = uuid.UUID("7f3d5c0a-4a62-4e8e-9b2a-110000000003")


def upgrade() -> None:
    """Create shipping tables, constraints, indexes, and seed carrier/permissions."""
    op.create_table(
        "shipping_carriers",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "supported_services",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "config_metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_shipping_carriers")),
        sa.UniqueConstraint("code", name=op.f("uq_shipping_carriers_code")),
    )
    op.create_index(
        op.f("ix_shipping_carriers_code"),
        "shipping_carriers",
        ["code"],
        unique=True,
    )

    op.create_table(
        "shipments",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("shipment_number", sa.String(length=64), nullable=False),
        sa.Column("order_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("carrier_code", sa.String(length=32), nullable=False),
        sa.Column("carrier_shipment_id", sa.String(length=128), nullable=True),
        sa.Column("tracking_number", sa.String(length=128), nullable=True),
        sa.Column("tracking_url", sa.String(length=512), nullable=True),
        sa.Column("shipping_method", sa.String(length=64), nullable=False),
        sa.Column(
            "status",
            sa.String(length=32),
            server_default=sa.text("'pending'"),
            nullable=False,
        ),
        sa.Column(
            "shipping_address_snapshot",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("shipped_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("estimated_delivery_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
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
            "status IN ('pending', 'ready_to_ship', 'packed', 'dispatched', "
            "'in_transit', 'out_for_delivery', 'delivered', 'delivery_failed', "
            "'returned_to_sender', 'cancelled')",
            name=op.f("ck_shipments_valid_status"),
        ),
        sa.ForeignKeyConstraint(
            ["order_id"],
            ["orders.id"],
            name=op.f("fk_shipments_order_id_orders"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_shipments")),
        sa.UniqueConstraint("shipment_number", name=op.f("uq_shipments_shipment_number")),
    )
    op.create_index(op.f("ix_shipments_carrier_code"), "shipments", ["carrier_code"], unique=False)
    op.create_index(
        op.f("ix_shipments_carrier_shipment_id"),
        "shipments",
        ["carrier_shipment_id"],
        unique=False,
    )
    op.create_index(op.f("ix_shipments_order_id"), "shipments", ["order_id"], unique=False)
    op.create_index(
        "ix_shipments_order_status",
        "shipments",
        ["order_id", "status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_shipments_shipment_number"),
        "shipments",
        ["shipment_number"],
        unique=True,
    )
    op.create_index(op.f("ix_shipments_status"), "shipments", ["status"], unique=False)
    op.create_index(
        op.f("ix_shipments_tracking_number"),
        "shipments",
        ["tracking_number"],
        unique=False,
    )

    op.create_table(
        "shipment_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("shipment_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("order_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("quantity > 0", name=op.f("ck_shipment_items_quantity_positive")),
        sa.ForeignKeyConstraint(
            ["order_item_id"],
            ["order_items.id"],
            name=op.f("fk_shipment_items_order_item_id_order_items"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["shipment_id"],
            ["shipments.id"],
            name=op.f("fk_shipment_items_shipment_id_shipments"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_shipment_items")),
        sa.UniqueConstraint(
            "shipment_id",
            "order_item_id",
            name="uq_shipment_items_shipment_order_item",
        ),
    )
    op.create_index(
        op.f("ix_shipment_items_order_item_id"),
        "shipment_items",
        ["order_item_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_shipment_items_shipment_id"),
        "shipment_items",
        ["shipment_id"],
        unique=False,
    )

    op.create_table(
        "shipment_tracking_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("shipment_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("event_code", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("description", sa.String(length=500), nullable=False),
        sa.Column("location", sa.String(length=200), nullable=True),
        sa.Column("event_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "source",
            sa.String(length=24),
            server_default=sa.text("'internal'"),
            nullable=False,
        ),
        sa.Column("provider_event_id", sa.String(length=128), nullable=True),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "source IN ('carrier', 'internal')",
            name=op.f("ck_shipment_tracking_events_valid_source"),
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"],
            ["users.id"],
            name=op.f("fk_shipment_tracking_events_actor_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["shipment_id"],
            ["shipments.id"],
            name=op.f("fk_shipment_tracking_events_shipment_id_shipments"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_shipment_tracking_events")),
    )
    op.create_index(
        op.f("ix_shipment_tracking_events_event_timestamp"),
        "shipment_tracking_events",
        ["event_timestamp"],
        unique=False,
    )
    op.create_index(
        op.f("ix_shipment_tracking_events_shipment_id"),
        "shipment_tracking_events",
        ["shipment_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_shipment_tracking_events_status"),
        "shipment_tracking_events",
        ["status"],
        unique=False,
    )
    op.create_index(
        "uq_shipment_tracking_events_provider_event",
        "shipment_tracking_events",
        ["shipment_id", "provider_event_id"],
        unique=True,
        postgresql_where=sa.text("provider_event_id IS NOT NULL"),
    )

    op.create_table(
        "shipping_webhook_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("provider_event_id", sa.String(length=128), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("payload_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "sanitized_summary",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "processing_status",
            sa.String(length=24),
            server_default=sa.text("'received'"),
            nullable=False,
        ),
        sa.Column(
            "received_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "processing_status IN ('received', 'processing', 'processed', 'failed', 'ignored')",
            name=op.f("ck_shipping_webhook_events_valid_processing_status"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_shipping_webhook_events")),
        sa.UniqueConstraint(
            "provider",
            "provider_event_id",
            name="uq_shipping_webhook_events_provider_event_id",
        ),
    )
    op.create_index(
        op.f("ix_shipping_webhook_events_event_type"),
        "shipping_webhook_events",
        ["event_type"],
        unique=False,
    )
    op.create_index(
        op.f("ix_shipping_webhook_events_processing_status"),
        "shipping_webhook_events",
        ["processing_status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_shipping_webhook_events_provider"),
        "shipping_webhook_events",
        ["provider"],
        unique=False,
    )
    op.create_index(
        op.f("ix_shipping_webhook_events_received_at"),
        "shipping_webhook_events",
        ["received_at"],
        unique=False,
    )

    carriers_table = sa.table(
        "shipping_carriers",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("code", sa.String()),
        sa.column("name", sa.String()),
        sa.column("is_active", sa.Boolean()),
        sa.column("supported_services", postgresql.JSONB(astext_type=sa.Text())),
        sa.column("config_metadata", postgresql.JSONB(astext_type=sa.Text())),
    )
    op.bulk_insert(
        carriers_table,
        [
            {
                "id": uuid.uuid5(_CARRIER_NS, "sandbox"),
                "code": "sandbox",
                "name": "Simulated Sandbox Carrier",
                "is_active": True,
                "supported_services": ["standard", "express", "pickup"],
                "config_metadata": {"mode": "sandbox", "simulated": True},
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

    ship_read_id = uuid.uuid5(_PERM_NS, "shipping:read")
    ship_manage_id = uuid.uuid5(_PERM_NS, "shipping:manage")
    admin_role_id = uuid.uuid5(_ROLE_NS, "admin")
    support_role_id = uuid.uuid5(_ROLE_NS, "support_agent")

    op.bulk_insert(
        permissions_table,
        [
            {
                "id": ship_read_id,
                "name": "shipping:read",
                "description": "Read shipments and tracking history",
            },
            {
                "id": ship_manage_id,
                "name": "shipping:manage",
                "description": "Create, pack, dispatch, and cancel shipments",
            },
        ],
    )
    op.bulk_insert(
        role_permissions_table,
        [
            {"role_id": admin_role_id, "permission_id": ship_read_id},
            {"role_id": admin_role_id, "permission_id": ship_manage_id},
            {"role_id": support_role_id, "permission_id": ship_read_id},
        ],
    )


def downgrade() -> None:
    """Remove shipping permissions, carrier seed, and drop shipping tables."""
    op.execute(
        sa.text(
            "DELETE FROM permissions WHERE name IN ('shipping:read', 'shipping:manage')"
        )
    )
    op.drop_index(
        op.f("ix_shipping_webhook_events_received_at"),
        table_name="shipping_webhook_events",
    )
    op.drop_index(
        op.f("ix_shipping_webhook_events_provider"),
        table_name="shipping_webhook_events",
    )
    op.drop_index(
        op.f("ix_shipping_webhook_events_processing_status"),
        table_name="shipping_webhook_events",
    )
    op.drop_index(
        op.f("ix_shipping_webhook_events_event_type"),
        table_name="shipping_webhook_events",
    )
    op.drop_table("shipping_webhook_events")

    op.drop_index(
        "uq_shipment_tracking_events_provider_event",
        table_name="shipment_tracking_events",
        postgresql_where=sa.text("provider_event_id IS NOT NULL"),
    )
    op.drop_index(
        op.f("ix_shipment_tracking_events_status"),
        table_name="shipment_tracking_events",
    )
    op.drop_index(
        op.f("ix_shipment_tracking_events_shipment_id"),
        table_name="shipment_tracking_events",
    )
    op.drop_index(
        op.f("ix_shipment_tracking_events_event_timestamp"),
        table_name="shipment_tracking_events",
    )
    op.drop_table("shipment_tracking_events")

    op.drop_index(op.f("ix_shipment_items_shipment_id"), table_name="shipment_items")
    op.drop_index(op.f("ix_shipment_items_order_item_id"), table_name="shipment_items")
    op.drop_table("shipment_items")

    op.drop_index(op.f("ix_shipments_tracking_number"), table_name="shipments")
    op.drop_index(op.f("ix_shipments_status"), table_name="shipments")
    op.drop_index(op.f("ix_shipments_shipment_number"), table_name="shipments")
    op.drop_index("ix_shipments_order_status", table_name="shipments")
    op.drop_index(op.f("ix_shipments_order_id"), table_name="shipments")
    op.drop_index(op.f("ix_shipments_carrier_shipment_id"), table_name="shipments")
    op.drop_index(op.f("ix_shipments_carrier_code"), table_name="shipments")
    op.drop_table("shipments")

    op.drop_index(op.f("ix_shipping_carriers_code"), table_name="shipping_carriers")
    op.drop_table("shipping_carriers")
