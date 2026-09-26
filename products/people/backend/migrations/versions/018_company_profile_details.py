"""Persist extended, tenant-specific Company Profile content."""


def _column(cursor, table, column):
    cursor.execute(
        "SELECT 1 FROM information_schema.COLUMNS "
        "WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND COLUMN_NAME=%s",
        (table, column),
    )
    return bool(cursor.fetchone())


def upgrade(conn):
    cursor = conn.cursor()
    try:
        if not _column(cursor, "company_profile", "profile_details"):
            cursor.execute("ALTER TABLE company_profile ADD COLUMN profile_details JSON NULL")
    finally:
        cursor.close()
