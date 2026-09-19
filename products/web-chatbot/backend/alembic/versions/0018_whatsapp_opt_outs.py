"""add whatsapp_opt_outs table

Revision ID: 0018_whatsapp_opt_outs
Revises: 0017_one_agent_per_channel
Create Date: 2026-09-17
"""
from alembic import op
import sqlalchemy as sa

revision = "0018_whatsapp_opt_outs"
down_revision = "0017_one_agent_per_channel"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "whatsapp_opt_outs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("visitor_number", sa.String(32), nullable=False),
        sa.Column("opted_out_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_whatsapp_opt_outs_tenant_id", "whatsapp_opt_outs", ["tenant_id"])
    op.create_index(
        "uq_whatsapp_opt_outs_tenant_visitor",
        "whatsapp_opt_outs",
        ["tenant_id", "visitor_number"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("uq_whatsapp_opt_outs_tenant_visitor", table_name="whatsapp_opt_outs")
    op.drop_index("ix_whatsapp_opt_outs_tenant_id", table_name="whatsapp_opt_outs")
    op.drop_table("whatsapp_opt_outs")
