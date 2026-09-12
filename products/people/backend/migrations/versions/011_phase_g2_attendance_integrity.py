"""Enforce one open self-service attendance session per tenant employee."""


def upgrade(conn):
    cursor = conn.cursor()
    try:
        cursor.execute("""SELECT tenant_id,employee_id FROM employee_checkins WHERE checkout_time IS NULL
                        GROUP BY tenant_id,employee_id HAVING COUNT(*)>1 LIMIT 1""")
        if cursor.fetchone():
            raise RuntimeError("Conflicting open attendance sessions require operator review")
        cursor.execute("""SELECT 1 FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE()
                        AND TABLE_NAME='employee_checkins' AND COLUMN_NAME='open_employee_id'""")
        if not cursor.fetchone():
            cursor.execute("ALTER TABLE employee_checkins ADD COLUMN open_employee_id INT NULL")
            cursor.execute("UPDATE employee_checkins SET open_employee_id=employee_id WHERE checkout_time IS NULL")
        cursor.execute("""SELECT 1 FROM information_schema.STATISTICS WHERE TABLE_SCHEMA=DATABASE()
                        AND TABLE_NAME='employee_checkins' AND INDEX_NAME='uq_checkins_one_open_session'""")
        if not cursor.fetchone():
            cursor.execute("CREATE UNIQUE INDEX uq_checkins_one_open_session ON employee_checkins(tenant_id,open_employee_id)")
        cursor.execute("""SELECT 1 FROM information_schema.STATISTICS WHERE TABLE_SCHEMA=DATABASE()
                        AND TABLE_NAME='attendance' AND INDEX_NAME='idx_attendance_tenant_date_employee'""")
        if not cursor.fetchone():
            cursor.execute("CREATE INDEX idx_attendance_tenant_date_employee ON attendance(tenant_id,date,employee_id)")
    finally:
        cursor.close()
