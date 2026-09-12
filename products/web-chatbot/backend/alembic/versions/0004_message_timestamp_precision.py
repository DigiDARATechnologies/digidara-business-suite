"""microsecond precision on message timestamps

Ordering messages within a conversation drives what Claude sees as chat
history; a plain DATETIME (whole-second precision) can tie multiple
messages sent within the same request/second to the same value.

Revision ID: 0004_message_timestamp_precision
Revises: 0003_agent_channel
Create Date: 2026-09-04
"""
from alembic import op
from sqlalchemy.dialects.mysql import DATETIME as MySQLDateTime

revision = "0004_message_timestamp_precision"
down_revision = "0003_agent_channel"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("messages", "created_at", type_=MySQLDateTime(fsp=6), existing_nullable=False)


def downgrade() -> None:
    op.alter_column("messages", "created_at", type_=MySQLDateTime(fsp=0), existing_nullable=False)
