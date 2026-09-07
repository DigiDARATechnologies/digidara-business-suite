"""token usage tracking

Revision ID: 0005_token_usage
Revises: 0004_message_timestamp_precision
Create Date: 2026-09-04
"""
from alembic import op
import sqlalchemy as sa

revision = "0005_token_usage"
down_revision = "0004_message_timestamp_precision"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "token_usages",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("agent_id", sa.String(36), sa.ForeignKey("agents.id"), nullable=False),
        sa.Column("conversation_id", sa.String(36), sa.ForeignKey("conversations.id"), nullable=False),
        sa.Column("provider", sa.String(20), nullable=False),
        sa.Column("input_tokens", sa.Integer(), nullable=False),
        sa.Column("output_tokens", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_index("ix_token_usages_tenant_id", "token_usages", ["tenant_id"])
    op.create_index("ix_token_usages_agent_id", "token_usages", ["agent_id"])
    op.create_index("ix_token_usages_conversation_id", "token_usages", ["conversation_id"])


def downgrade() -> None:
    op.drop_table("token_usages")
