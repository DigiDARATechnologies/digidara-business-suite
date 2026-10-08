"""agents.setup_completed: whether the owner has finished the setup steps

Revision ID: 0027_agent_setup_completed
Revises: 0026_billing
Create Date: 2026-10-07
"""
import sqlalchemy as sa
from alembic import op

revision = "0027_agent_setup_completed"
down_revision = "0026_billing"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("agents", sa.Column("setup_completed", sa.Boolean(), nullable=False, server_default=sa.false()))
    # Agents created before this flag existed are already configured and live.
    op.execute("UPDATE agents SET setup_completed = 1")


def downgrade() -> None:
    op.drop_column("agents", "setup_completed")
