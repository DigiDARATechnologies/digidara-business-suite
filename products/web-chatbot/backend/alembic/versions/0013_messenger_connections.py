"""add messenger_connections table

Revision ID: 0013_messenger_connections
Revises: 0012_whatsapp_connections
Create Date: 2026-09-09
"""
from alembic import op
import sqlalchemy as sa

revision = "0013_messenger_connections"
down_revision = "0012_whatsapp_connections"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "messenger_connections",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("agent_id", sa.String(36), sa.ForeignKey("agents.id"), nullable=False, unique=True),
        sa.Column("page_id", sa.String(64), nullable=False, unique=True),
        sa.Column("page_access_token", sa.Text(), nullable=False),
        sa.Column("page_name", sa.String(255), nullable=True),
        sa.Column("connected_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_messenger_connections_tenant_id", "messenger_connections", ["tenant_id"])
    op.create_index("ix_messenger_connections_page_id", "messenger_connections", ["page_id"])


def downgrade() -> None:
    op.drop_index("ix_messenger_connections_page_id", table_name="messenger_connections")
    op.drop_index("ix_messenger_connections_tenant_id", table_name="messenger_connections")
    op.drop_table("messenger_connections")
