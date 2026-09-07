"""add whatsapp_connections table

Revision ID: 0012_whatsapp_connections
Revises: 0011_lead_capture_fields
Create Date: 2026-09-07

One row per agent connected to a WhatsApp Business number via Meta's
Embedded Signup. `phone_number_id` is UNIQUE — Meta guarantees it's globally
unique across every WhatsApp Business Account, so this column is the single
source of truth the inbound webhook uses to route a message to the correct
tenant/agent, and the DB constraint is what makes cross-tenant routing
impossible at the data layer (not just application logic).
"""
from alembic import op
import sqlalchemy as sa

revision = "0012_whatsapp_connections"
down_revision = "0011_lead_capture_fields"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "whatsapp_connections",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("agent_id", sa.String(36), sa.ForeignKey("agents.id"), nullable=False, unique=True),
        sa.Column("phone_number_id", sa.String(64), nullable=False, unique=True),
        sa.Column("waba_id", sa.String(64), nullable=False),
        sa.Column("access_token", sa.Text(), nullable=False),
        sa.Column("display_phone_number", sa.String(32), nullable=True),
        sa.Column("connected_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_whatsapp_connections_tenant_id", "whatsapp_connections", ["tenant_id"])
    op.create_index("ix_whatsapp_connections_phone_number_id", "whatsapp_connections", ["phone_number_id"])


def downgrade() -> None:
    op.drop_index("ix_whatsapp_connections_phone_number_id", table_name="whatsapp_connections")
    op.drop_index("ix_whatsapp_connections_tenant_id", table_name="whatsapp_connections")
    op.drop_table("whatsapp_connections")
