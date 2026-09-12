"""add crm_outbox_events table

Revision ID: 0015_crm_outbox
Revises: 0014_instagram_connections
Create Date: 2026-09-13
"""
from alembic import op
import sqlalchemy as sa

revision = "0015_crm_outbox"
down_revision = "0014_instagram_connections"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "crm_outbox_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("lead_id", sa.String(36), sa.ForeignKey("leads.id"), nullable=False),
        sa.Column("event_key", sa.String(190), nullable=False, unique=True),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("external_id", sa.String(190), nullable=False),
        sa.Column("payload_json", sa.Text(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("next_attempt_at", sa.DateTime(), nullable=True),
        sa.Column("delivered_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_crm_outbox_events_tenant_id", "crm_outbox_events", ["tenant_id"])
    op.create_index("ix_crm_outbox_events_lead_id", "crm_outbox_events", ["lead_id"])
    op.create_index("ix_crm_outbox_retry", "crm_outbox_events", ["status", "next_attempt_at"])


def downgrade() -> None:
    op.drop_index("ix_crm_outbox_retry", table_name="crm_outbox_events")
    op.drop_index("ix_crm_outbox_events_lead_id", table_name="crm_outbox_events")
    op.drop_index("ix_crm_outbox_events_tenant_id", table_name="crm_outbox_events")
    op.drop_table("crm_outbox_events")
