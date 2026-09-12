"""Private attachments for announcements and company policies."""

def _column(cursor, table, column):
    cursor.execute("SELECT 1 FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND COLUMN_NAME=%s", (table, column))
    return bool(cursor.fetchone())


def upgrade(conn):
    cursor = conn.cursor()
    try:
        for table in ("announcements", "company_policies"):
            if not _column(cursor, table, "attachment_name"):
                cursor.execute(f"ALTER TABLE {table} ADD COLUMN attachment_name VARCHAR(255) NULL")
            if not _column(cursor, table, "attachment_path"):
                cursor.execute(f"ALTER TABLE {table} ADD COLUMN attachment_path VARCHAR(255) NULL")
    finally:
        cursor.close()
