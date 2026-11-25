"""Family members: per-employee family card with birthdays and anniversaries.

Creates the employee_family_members table so employees can record family
members (Spouse, Child, Parent, Sibling, Other) along with optional date of
birth and anniversary dates for celebration reminders.
"""


def _table(cursor, name):
    cursor.execute(
        'SELECT 1 FROM information_schema.TABLES '
        'WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s LIMIT 1',
        (name,)
    )
    return bool(cursor.fetchone())


def _index(cursor, table, name):
    cursor.execute(
        'SELECT 1 FROM information_schema.STATISTICS '
        'WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND INDEX_NAME=%s LIMIT 1',
        (table, name)
    )
    return bool(cursor.fetchone())


def upgrade(conn):
    cursor = conn.cursor()
    try:
        if not _table(cursor, 'employee_family_members'):
            cursor.execute("""
                CREATE TABLE employee_family_members (
                    id              INT          NOT NULL AUTO_INCREMENT,
                    tenant_id       INT          NOT NULL,
                    employee_id     INT          NOT NULL,
                    name            VARCHAR(150) NOT NULL,
                    relationship    VARCHAR(100) NOT NULL,
                    date_of_birth   DATE         NULL,
                    anniversary_date DATE        NULL,
                    notes           VARCHAR(255) NULL,
                    created_at      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
                                                 ON UPDATE CURRENT_TIMESTAMP,
                    PRIMARY KEY (id)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            """)

        if not _index(cursor, 'employee_family_members', 'idx_family_tenant_employee'):
            cursor.execute(
                'CREATE INDEX idx_family_tenant_employee '
                'ON employee_family_members (tenant_id, employee_id)'
            )
    finally:
        cursor.close()


def downgrade(conn):
    cursor = conn.cursor()
    try:
        cursor.execute('DROP TABLE IF EXISTS employee_family_members')
    finally:
        cursor.close()


def describe():
    return "016 – create employee_family_members table"
