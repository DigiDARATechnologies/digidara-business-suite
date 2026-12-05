"""Family members: richer profile details (gender, occupation, dependent flag)."""

_COLUMNS = {
    'gender': 'VARCHAR(20) NULL',
    'occupation': 'VARCHAR(100) NULL',
    'is_dependent': 'TINYINT(1) NOT NULL DEFAULT 0',
}


def _column(cursor, table, name):
    cursor.execute(
        'SELECT 1 FROM information_schema.COLUMNS '
        'WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND COLUMN_NAME=%s LIMIT 1',
        (table, name)
    )
    return bool(cursor.fetchone())


def upgrade(conn):
    cursor = conn.cursor()
    try:
        for name, ddl in _COLUMNS.items():
            if not _column(cursor, 'employee_family_members', name):
                cursor.execute(f'ALTER TABLE employee_family_members ADD COLUMN {name} {ddl}')
    finally:
        cursor.close()


def downgrade(conn):
    cursor = conn.cursor()
    try:
        for name in _COLUMNS:
            if _column(cursor, 'employee_family_members', name):
                cursor.execute(f'ALTER TABLE employee_family_members DROP COLUMN {name}')
    finally:
        cursor.close()


def describe():
    return "017 – family member gender, occupation, dependent flag"
