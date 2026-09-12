"""add instagram_connections table

Revision ID: 0014_instagram_connections
Revises: 0013_messenger_connections
Create Date: 2026-09-11
"""
from alembic import op
import sqlalchemy as sa

revision = "0014_instagram_connections"
down_revision = "0013_messenger_connections"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "instagram_connections",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("agent_id", sa.String(36), sa.ForeignKey("agents.id"), nullable=False, unique=True),
        sa.Column("ig_account_id", sa.String(64), nullable=False, unique=True),
        sa.Column("page_id", sa.String(64), nullable=False),
        sa.Column("access_token", sa.Text(), nullable=False),
        sa.Column("ig_username", sa.String(255), nullable=True),
        sa.Column("connected_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_instagram_connections_tenant_id", "instagram_connections", ["tenant_id"])
    op.create_index("ix_instagram_connections_ig_account_id", "instagram_connections", ["ig_account_id"])


def downgrade() -> None:
    op.drop_index("ix_instagram_connections_ig_account_id", table_name="instagram_connections")
    op.drop_index("ix_instagram_connections_tenant_id", table_name="instagram_connections")
    op.drop_table("instagram_connections")
