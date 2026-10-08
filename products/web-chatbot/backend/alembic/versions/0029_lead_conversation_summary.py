"""Lead conversation summary (AI-written, shown to the business owner)

Revision ID: 0029_lead_summary
Revises: 0028_ai_engine
Create Date: 2026-10-08
"""
import sqlalchemy as sa
from alembic import op

revision = "0029_lead_summary"
down_revision = "0028_ai_engine"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("leads", sa.Column("conversation_summary", sa.Text(), nullable=True))
    op.add_column("leads", sa.Column("summary_message_count", sa.Integer(), nullable=False, server_default="0"))


def downgrade() -> None:
    op.drop_column("leads", "summary_message_count")
    op.drop_column("leads", "conversation_summary")
