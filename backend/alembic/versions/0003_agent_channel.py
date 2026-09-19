"""add channel to agents

Revision ID: 0003_agent_channel
Revises: 0002_local_auth
Create Date: 2026-09-04
"""
from alembic import op
import sqlalchemy as sa

revision = "0003_agent_channel"
down_revision = "0002_local_auth"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("agents", sa.Column("channel", sa.String(20), nullable=False, server_default="website"))
    op.alter_column("agents", "channel", server_default=None)
    op.create_check_constraint(
        "ck_agents_channel", "agents", "channel IN ('website', 'whatsapp', 'messenger', 'instagram')"
    )


def downgrade() -> None:
    op.drop_constraint("ck_agents_channel", "agents", type_="check")
    op.drop_column("agents", "channel")
