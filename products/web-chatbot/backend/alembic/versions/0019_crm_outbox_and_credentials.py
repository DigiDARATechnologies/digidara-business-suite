"""add crm_outbox_events and crm_credentials tables

Revision ID: 0019_crm_outbox_and_credentials
Revises: 0018_whatsapp_opt_outs
Create Date: 2026-09-19
"""
from alembic import op
import sqlalchemy as sa

revision = "0019_crm_outbox_and_credentials"
down_revision = "0018_whatsapp_opt_outs"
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

    op.create_table(
        "crm_credentials",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("credential_ciphertext", sa.Text(), nullable=False),
        sa.Column("last_four", sa.String(8), nullable=True),
        sa.Column("rotated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    # Unique (not just indexed) -- enforces one credential row per tenant at
    # the database level, matching CrmCredential's SQLAlchemy definition.
    op.create_index("ix_crm_credentials_tenant_id", "crm_credentials", ["tenant_id"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_crm_credentials_tenant_id", table_name="crm_credentials")
    op.drop_table("crm_credentials")
    op.drop_index("ix_crm_outbox_retry", table_name="crm_outbox_events")
    op.drop_index("ix_crm_outbox_events_lead_id", table_name="crm_outbox_events")
    op.drop_index("ix_crm_outbox_events_tenant_id", table_name="crm_outbox_events")
    op.drop_table("crm_outbox_events")
