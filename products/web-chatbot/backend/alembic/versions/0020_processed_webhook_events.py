"""add processed_webhook_events table for Meta webhook idempotency

Revision ID: 0020_processed_webhook_events
Revises: 0019_crm_outbox_and_credentials
Create Date: 2026-09-24
"""
from alembic import op
import sqlalchemy as sa

revision = "0020_processed_webhook_events"
down_revision = "0019_crm_outbox_and_credentials"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "processed_webhook_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("provider", sa.String(20), nullable=False),
        sa.Column("event_id", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index(
        "uq_processed_webhook_events_provider_event",
        "processed_webhook_events",
        ["provider", "event_id"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("uq_processed_webhook_events_provider_event", table_name="processed_webhook_events")
    op.drop_table("processed_webhook_events")
