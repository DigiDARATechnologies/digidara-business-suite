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
