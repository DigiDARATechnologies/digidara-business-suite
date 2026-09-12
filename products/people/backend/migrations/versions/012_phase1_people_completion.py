"""Department master, announcement lifecycle and authoritative policies."""


def _column(cursor, table, column):
    cursor.execute("SELECT 1 FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND COLUMN_NAME=%s", (table, column))
    return bool(cursor.fetchone())


def upgrade(conn):
    cursor = conn.cursor()
    try:
        cursor.execute("""CREATE TABLE IF NOT EXISTS departments (
            id INT AUTO_INCREMENT PRIMARY KEY, tenant_id BIGINT NOT NULL, name VARCHAR(100) NOT NULL,
            is_active BOOLEAN NOT NULL DEFAULT TRUE, created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            UNIQUE KEY uq_departments_tenant_name (tenant_id,name), KEY idx_departments_tenant_active (tenant_id,is_active),
            UNIQUE KEY uq_departments_id_tenant (id,tenant_id),
            CONSTRAINT fk_departments_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""")
        if not _column(cursor, "employees", "department_id"):
            cursor.execute("ALTER TABLE employees ADD COLUMN department_id INT NULL")
        cursor.execute("""INSERT INTO departments (tenant_id,name)
            SELECT tenant_id,TRIM(department) FROM employees
            WHERE department IS NOT NULL AND TRIM(department)<>''
            GROUP BY tenant_id,TRIM(department) ON DUPLICATE KEY UPDATE name=VALUES(name)""")
        cursor.execute("""UPDATE employees e JOIN departments d ON d.tenant_id=e.tenant_id AND d.name COLLATE utf8mb4_unicode_ci = TRIM(e.department) COLLATE utf8mb4_unicode_ci
            SET e.department_id=d.id WHERE e.department_id IS NULL AND e.department IS NOT NULL AND TRIM(e.department)<>''""")
        cursor.execute("SELECT 1 FROM information_schema.STATISTICS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='employees' AND INDEX_NAME='idx_employees_tenant_department'")
        if not cursor.fetchone(): cursor.execute("CREATE INDEX idx_employees_tenant_department ON employees(tenant_id,department_id)")
        cursor.execute("SELECT 1 FROM information_schema.TABLE_CONSTRAINTS WHERE CONSTRAINT_SCHEMA=DATABASE() AND TABLE_NAME='employees' AND CONSTRAINT_NAME='fk_employees_department_tenant'")
        if not cursor.fetchone(): cursor.execute("ALTER TABLE employees ADD CONSTRAINT fk_employees_department_tenant FOREIGN KEY (department_id,tenant_id) REFERENCES departments(id,tenant_id) ON DELETE RESTRICT")
        if not _column(cursor, "announcements", "status"):
            cursor.execute("ALTER TABLE announcements ADD COLUMN status VARCHAR(20) NOT NULL DEFAULT 'Draft'")
        if not _column(cursor, "announcements", "published_at"):
            cursor.execute("ALTER TABLE announcements ADD COLUMN published_at DATETIME NULL")
        if not _column(cursor, "announcements", "updated_at"):
            cursor.execute("ALTER TABLE announcements ADD COLUMN updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP")
        cursor.execute("""CREATE TABLE IF NOT EXISTS company_policies (
            id INT AUTO_INCREMENT PRIMARY KEY, tenant_id BIGINT NOT NULL, title VARCHAR(255) NOT NULL, content TEXT NOT NULL,
            is_published BOOLEAN NOT NULL DEFAULT FALSE, created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            KEY idx_policies_tenant_published (tenant_id,is_published),
            CONSTRAINT fk_policies_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""")
    finally:
        cursor.close()

