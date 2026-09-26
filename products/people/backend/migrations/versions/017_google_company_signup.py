"""Google self-signup for new companies.

A new company owner types the company name and continues with Google; the
name travels with the single-use OAuth transaction until Google confirms the
owner's identity, then the workspace is created. Adds one nullable column.

Rollback: ALTER TABLE oauth_login_transactions DROP COLUMN company_name.
"""


def _column(cursor, table, column):
    cursor.execute("SELECT 1 FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND COLUMN_NAME=%s", (table, column))
    return bool(cursor.fetchone())


def upgrade(conn):
    cursor = conn.cursor()
    try:
        if not _column(cursor, "oauth_login_transactions", "company_name"):
            cursor.execute("ALTER TABLE oauth_login_transactions ADD COLUMN company_name VARCHAR(120) NULL")
    finally:
        cursor.close()
