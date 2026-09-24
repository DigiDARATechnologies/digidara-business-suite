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

Every table is converted, not just messages: MySQL 8 rejects converting one
side of a foreign key on its own (error 3780, e.g. messages.conversation_id
vs conversations.id), so the whole schema moves together with
FOREIGN_KEY_CHECKS off for the duration and ends up consistent again.
Tables already on utf8mb4_unicode_ci are skipped, so this is a no-op on
databases that were provisioned with that default.

Revision ID: 0021_messages_utf8mb4
Revises: 0020_processed_webhook_events
Create Date: 2026-09-24
"""
import sqlalchemy as sa
from alembic import op

revision = "0021_messages_utf8mb4"
down_revision = "0020_processed_webhook_events"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER DATABASE CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    tables = op.get_bind().execute(sa.text(
        "SELECT TABLE_NAME FROM information_schema.TABLES "
        "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_TYPE = 'BASE TABLE' "
        "AND (TABLE_COLLATION IS NULL OR TABLE_COLLATION <> 'utf8mb4_unicode_ci')"
    )).scalars().all()
    op.execute("SET FOREIGN_KEY_CHECKS = 0")
    try:
        for table in tables:
            op.execute(f"ALTER TABLE `{table}` CONVERT TO CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    finally:
        op.execute("SET FOREIGN_KEY_CHECKS = 1")


def downgrade() -> None:
    # Intentionally a no-op: the upgrade only widens the charset, and
    # narrowing back to utf8mb3 would fail (error 1366) on any row that has
    # since stored a 4-byte character.
    pass
