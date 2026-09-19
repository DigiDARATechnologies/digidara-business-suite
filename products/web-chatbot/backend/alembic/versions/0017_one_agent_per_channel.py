"""enforce one agent per channel per tenant

Revision ID: 0017_one_agent_per_channel
Revises: 0016_lead_scoring
Create Date: 2026-09-15
"""
from alembic import op

revision = "0017_one_agent_per_channel"
down_revision = "0016_lead_scoring"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_unique_constraint("uq_agents_tenant_channel", "agents", ["tenant_id", "channel"])


def downgrade() -> None:
    op.drop_constraint("uq_agents_tenant_channel", "agents", type_="unique")
