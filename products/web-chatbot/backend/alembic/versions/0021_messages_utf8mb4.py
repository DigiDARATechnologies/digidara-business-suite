"""convert database default and messages table to utf8mb4

No migration here ever pinned an explicit charset on CREATE TABLE, so every
table silently inherited whatever the connecting database's default charset
happened to be at creation time. That's fine on environments provisioned
with a utf8mb4 default, but a database provisioned with the older utf8
(alias utf8mb3) default produces tables that physically cannot store 4-byte
UTF-8 (emoji, some non-Latin scripts) -- messages.text hits MySQL error 1366
the moment an AI reply starts with an emoji.

CONVERT TO CHARACTER SET is safe and non-lossy here: every byte sequence
that was valid utf8mb3 is already valid utf8mb4 byte-for-byte, so existing
rows are preserved as-is: this only widens what CAN be stored going
forward. ALTER DATABASE with no name applies to the connection's current
database, so this doesn't need to know the schema name (it differs across
environments -- see the DATABASE_URL values in .env.example).

Revision ID: 0021_messages_utf8mb4
Revises: 0020_processed_webhook_events
Create Date: 2026-09-24
"""
from alembic import op

revision = "0021_messages_utf8mb4"
down_revision = "0020_processed_webhook_events"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER DATABASE CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    op.execute("ALTER TABLE messages CONVERT TO CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")


def downgrade() -> None:
    # Safe only if no 4-byte character has been stored since the upgrade --
    # MySQL itself enforces that: this fails loudly with error 1366 rather
    # than silently truncating/corrupting data if that's not the case.
    op.execute("ALTER TABLE messages CONVERT TO CHARACTER SET utf8mb3 COLLATE utf8mb3_general_ci")
