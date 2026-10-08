"""Per-agent phone country for lead capture validation

Revision ID: 0031_phone_region
Revises: 0030_agent_pause
Create Date: 2026-10-08
"""
import sqlalchemy as sa
from alembic import op

revision = "0031_phone_region"
down_revision = "0030_agent_pause"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("agents", sa.Column("phone_region", sa.String(8), nullable=False, server_default="IN"))


def downgrade() -> None:
    op.drop_column("agents", "phone_region")
