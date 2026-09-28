"""agent allowed_domains for widget embedding

NULL/empty means the widget only works on localhost -- existing website
agents must have their live domain added before their embeds work again.

Revision ID: 0024_agent_allowed_domains
Revises: 0023_password_changed_at
Create Date: 2026-09-25
"""
import sqlalchemy as sa
from alembic import op

revision = "0024_agent_allowed_domains"
down_revision = "0023_password_changed_at"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("agents", sa.Column("allowed_domains", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("agents", "allowed_domains")
