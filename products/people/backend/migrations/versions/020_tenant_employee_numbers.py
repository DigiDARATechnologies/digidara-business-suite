"""Add stable, tenant-local employee numbers without changing internal IDs."""


def upgrade(conn):
    cursor = conn.cursor()
    try:
        cursor.execute("""
            SELECT 1 FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='employees'
              AND COLUMN_NAME='employee_number'
            LIMIT 1
        """)
        if not cursor.fetchone():
            cursor.execute("ALTER TABLE employees ADD COLUMN employee_number INT NULL AFTER tenant_id")

        # A restored production dump can retain the original account as this
        # trigger's DEFINER. Disposable CI databases intentionally do not
        # create that account, so any employees UPDATE would fail with MySQL
        # 1449. Recreate the application-owned trigger under the migration
        # account before backfilling; its behavior remains unchanged.
        cursor.execute("DROP TRIGGER IF EXISTS people_session_employee_revoke")
        cursor.execute("""
            CREATE TRIGGER people_session_employee_revoke
            AFTER UPDATE ON employees FOR EACH ROW
            BEGIN
                IF NEW.status <> 'Active' OR OLD.tenant_id <> NEW.tenant_id THEN
                    UPDATE refresh_tokens rt
                    JOIN tenant_memberships tm ON tm.id = rt.membership_id
                    SET rt.revoked_at = COALESCE(rt.revoked_at, CURRENT_TIMESTAMP)
                    WHERE tm.employee_id = OLD.id
                      AND tm.tenant_id = OLD.tenant_id;
                END IF;
            END
        """)

        # Preserve creation order for existing workspaces.  The global primary
        # key remains the identifier used by foreign keys; this is the number a
        # person sees within their own company.
        cursor.execute("""
            UPDATE employees e
            JOIN (
                SELECT current_employee.id, COUNT(earlier_employee.id) AS employee_number
                FROM employees current_employee
                JOIN employees earlier_employee
                  ON earlier_employee.tenant_id = current_employee.tenant_id
                 AND earlier_employee.id <= current_employee.id
                GROUP BY current_employee.id
            ) numbered ON numbered.id = e.id
            SET e.employee_number = numbered.employee_number
            WHERE e.employee_number IS NULL
        """)
        cursor.execute("ALTER TABLE employees MODIFY employee_number INT NOT NULL")

        cursor.execute("""
            SELECT 1 FROM information_schema.STATISTICS
            WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='employees'
              AND INDEX_NAME='uq_employees_tenant_number'
            LIMIT 1
        """)
        if not cursor.fetchone():
            cursor.execute(
                "CREATE UNIQUE INDEX uq_employees_tenant_number "
                "ON employees(tenant_id, employee_number)"
            )

        conn.commit()
    finally:
        cursor.close()
