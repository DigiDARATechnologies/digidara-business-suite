"""Phase 1 additive SaaS foundation.

Rollback guidance: do not drop tenant/audit columns after application writes begin.
For a pre-release rollback, restore the pre-migration backup. The migration deliberately
preserves every existing table and column.
"""

LEGACY_TENANT_SLUG = "digidara"


def _column_exists(cursor, table, column):
    cursor.execute(
        "SELECT 1 FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND COLUMN_NAME=%s",
        (table, column),
    )
    return cursor.fetchone() is not None


def _index_exists(cursor, table, index):
    cursor.execute(
        "SELECT 1 FROM information_schema.STATISTICS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND INDEX_NAME=%s",
        (table, index),
    )
    return cursor.fetchone() is not None


def _add_tenant_column(cursor, table):
    if not _column_exists(cursor, table, "tenant_id"):
        cursor.execute(f"ALTER TABLE `{table}` ADD COLUMN tenant_id BIGINT NULL")
    index = f"idx_{table}_tenant"
    if not _index_exists(cursor, table, index):
        cursor.execute(f"CREATE INDEX `{index}` ON `{table}` (tenant_id)")


def upgrade(conn):
    cursor = conn.cursor()
    try:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS tenants (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                name VARCHAR(255) NOT NULL,
                slug VARCHAR(100) NOT NULL UNIQUE,
                status ENUM('ACTIVE','INACTIVE','SUSPENDED') NOT NULL DEFAULT 'ACTIVE',
                country VARCHAR(100) NOT NULL DEFAULT 'India',
                timezone VARCHAR(100) NOT NULL DEFAULT 'Asia/Kolkata',
                currency CHAR(3) NOT NULL DEFAULT 'INR',
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        cursor.execute("""
            INSERT INTO tenants (name, slug, status, country, timezone, currency)
            VALUES ('DigiDARA', %s, 'ACTIVE', 'India', 'Asia/Kolkata', 'INR')
            ON DUPLICATE KEY UPDATE name=VALUES(name)
        """, (LEGACY_TENANT_SLUG,))
        cursor.execute("SELECT id FROM tenants WHERE slug=%s", (LEGACY_TENANT_SLUG,))
        tenant_id = cursor.fetchone()[0]

        for table in (
            "employees", "attendance", "employee_checkins", "leave_requests", "payments",
            "payroll", "activity", "employee_documents", "resignation_requests",
            "notifications", "announcements", "events", "company_profile"
        ):
            _add_tenant_column(cursor, table)

        cursor.execute("UPDATE employees SET tenant_id=%s WHERE tenant_id IS NULL", (tenant_id,))
        for table in ("attendance", "employee_checkins", "leave_requests", "payments", "payroll", "activity", "employee_documents", "resignation_requests"):
            cursor.execute(f"""
                UPDATE `{table}` child
                JOIN employees e ON e.id=child.employee_id
                SET child.tenant_id=e.tenant_id
                WHERE child.tenant_id IS NULL
            """)
        for table in ("notifications", "announcements", "events", "company_profile"):
            cursor.execute(f"UPDATE `{table}` SET tenant_id=%s WHERE tenant_id IS NULL", (tenant_id,))
        for table in (
            "employees", "attendance", "employee_checkins", "leave_requests", "payments",
            "payroll", "activity", "employee_documents", "resignation_requests",
            "notifications", "announcements", "events", "company_profile"
        ):
            cursor.execute(f"ALTER TABLE `{table}` MODIFY tenant_id BIGINT NOT NULL")

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS tenant_memberships (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                tenant_id BIGINT NOT NULL,
                user_id INT NOT NULL,
                employee_id INT NULL,
                role ENUM('PLATFORM_SUPER_ADMIN','COMPANY_ADMIN','HR_ADMIN','EMPLOYEE') NOT NULL,
                status ENUM('ACTIVE','INACTIVE','SUSPENDED','ACTIVATION_REQUIRED') NOT NULL DEFAULT 'ACTIVE',
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                UNIQUE KEY uq_membership_tenant_user (tenant_id, user_id),
                KEY idx_membership_user_status (user_id, status),
                CONSTRAINT fk_membership_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id),
                CONSTRAINT fk_membership_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                CONSTRAINT fk_membership_employee FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE SET NULL
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        cursor.execute("""
            INSERT INTO tenant_memberships (tenant_id, user_id, employee_id, role, status)
            SELECT %s, u.id, u.employee_id,
                   CASE WHEN LOWER(u.role) IN ('admin','administrator') THEN 'COMPANY_ADMIN' ELSE 'EMPLOYEE' END,
                   CASE WHEN u.account_status='Active' THEN 'ACTIVE' ELSE 'SUSPENDED' END
            FROM users u
            ON DUPLICATE KEY UPDATE employee_id=VALUES(employee_id)
        """, (tenant_id,))

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS audit_events (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                tenant_id BIGINT NULL,
                actor_id INT NULL,
                action VARCHAR(120) NOT NULL,
                resource_type VARCHAR(100) NOT NULL,
                resource_id VARCHAR(100) NULL,
                result ENUM('SUCCESS','FAILURE','DENIED') NOT NULL,
                ip_address VARCHAR(45) NULL,
                old_values JSON NULL,
                new_values JSON NULL,
                metadata JSON NULL,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                KEY idx_audit_tenant_created (tenant_id, created_at),
                CONSTRAINT fk_audit_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS account_activation_tokens (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                user_id INT NOT NULL,
                token_hash CHAR(64) NOT NULL UNIQUE,
                expires_at DATETIME NOT NULL,
                used_at DATETIME NULL,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                CONSTRAINT fk_activation_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)

        cursor.execute("SELECT COUNT(*) FROM employees WHERE tenant_id IS NULL")
        if cursor.fetchone()[0]:
            raise RuntimeError("employees backfill left rows without a tenant")
        conn.commit()
    finally:
        cursor.close()
