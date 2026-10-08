"""Agent pause / resume with an owner-written away message

Revision ID: 0030_agent_pause
Revises: 0029_lead_summary
Create Date: 2026-10-08
"""
import sqlalchemy as sa
from alembic import op

revision = "0030_agent_pause"
down_revision = "0029_lead_summary"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("agents", sa.Column("paused", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("agents", sa.Column("paused_message", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("agents", "paused_message")
    op.drop_column("agents", "paused")
