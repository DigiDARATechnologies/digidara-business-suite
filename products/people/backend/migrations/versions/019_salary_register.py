"""Salary register: per-month editable payroll sheet rows (UAN/ESI, days worked, overrides)."""


def _table(cursor, name):
    cursor.execute(
        'SELECT 1 FROM information_schema.TABLES WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s LIMIT 1',
        (name,)
    )
    return bool(cursor.fetchone())


def upgrade(conn):
    cursor = conn.cursor()
    try:
        if not _table(cursor, 'salary_register'):
            cursor.execute("""
                CREATE TABLE salary_register (
                    id          INT         NOT NULL AUTO_INCREMENT,
                    tenant_id   INT         NOT NULL,
                    month       VARCHAR(7)  NOT NULL,
                    employee_id INT         NOT NULL,
                    data        LONGTEXT    NOT NULL,
                    updated_at  DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP
                                            ON UPDATE CURRENT_TIMESTAMP,
                    PRIMARY KEY (id),
                    UNIQUE KEY uq_salary_register (tenant_id, month, employee_id)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            """)
    finally:
        cursor.close()


def downgrade(conn):
    cursor = conn.cursor()
    try:
        cursor.execute('DROP TABLE IF EXISTS salary_register')
    finally:
        cursor.close()


def describe():
    return "019 – salary_register (editable monthly salary sheet)"
