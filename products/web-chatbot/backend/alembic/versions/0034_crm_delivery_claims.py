"""Atomic CRM delivery claims.
Revision ID: 0034_crm_delivery_claims
Revises: 0033_monthly_plans
"""
from alembic import op
import sqlalchemy as sa
revision = "0034_crm_delivery_claims"
down_revision = "0033_monthly_plans"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("crm_outbox_events", sa.Column("claim_token", sa.String(32), nullable=True))
    op.add_column("crm_outbox_events", sa.Column("claim_until", sa.DateTime(), nullable=True))


def downgrade():
    op.drop_column("crm_outbox_events", "claim_until")
    op.drop_column("crm_outbox_events", "claim_token")
