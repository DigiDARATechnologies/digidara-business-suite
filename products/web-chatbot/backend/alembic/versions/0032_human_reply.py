"""Owner replies from the dashboard: per-conversation human mode, and who wrote each message

Revision ID: 0032_human_reply
Revises: 0031_phone_region
Create Date: 2026-10-08
"""
import sqlalchemy as sa
from alembic import op

revision = "0032_human_reply"
down_revision = "0031_phone_region"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("conversations", sa.Column("human_mode", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("conversations", sa.Column("human_mode_at", sa.DateTime(), nullable=True))
    # Set on messages the business wrote by hand from the dashboard (NULL = visitor or AI).
    op.add_column("messages", sa.Column("sent_by_user_id", sa.String(255), nullable=True))

    # Until now an AI handoff on Instagram/Messenger paused the AI by moving the lead to "Contacted".
    # Pausing is now a flag on the conversation, so carry the existing pauses over.
    op.execute(
        sa.text(
            "UPDATE conversations SET human_mode = :on "
            "WHERE channel IN ('messenger', 'instagram') "
            "AND id IN (SELECT conversation_id FROM leads WHERE stage = 'Contacted')"
        ).bindparams(on=True)
    )


def downgrade() -> None:
    op.drop_column("messages", "sent_by_user_id")
    op.drop_column("conversations", "human_mode_at")
    op.drop_column("conversations", "human_mode")
