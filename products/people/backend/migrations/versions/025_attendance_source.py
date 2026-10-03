"""Identify the source contributing to each normalized attendance day."""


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
        if not _column(cursor, "attendance", "attendance_source"):
            cursor.execute(
                "ALTER TABLE attendance ADD COLUMN attendance_source "
                "VARCHAR(20) NOT NULL DEFAULT 'MANUAL'"
            )
        cursor.execute("""
            UPDATE attendance
            SET attendance_source = CASE
                WHEN remarks LIKE 'Synced:%' THEN 'HIKVISION'
                WHEN status='WFH' OR remarks LIKE 'Work From Home%' THEN 'WFH'
                ELSE attendance_source
            END
            WHERE attendance_source='MANUAL'
        """)
    finally:
        cursor.close()
