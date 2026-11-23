"""Enterprise security foundation: MFA credentials, AES-256 encrypted fields, storage metadata, and audit indexes.

All schema changes are strictly additive and non-breaking.
"""


def _column(cursor, table, column):
    cursor.execute(
        "SELECT 1 FROM information_schema.COLUMNS "
        "WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND COLUMN_NAME=%s",
        (table, column),
    )
    return bool(cursor.fetchone())


def _index(cursor, table, index_name):
    cursor.execute(
        "SELECT 1 FROM information_schema.STATISTICS "
        "WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND INDEX_NAME=%s",
        (table, index_name),
    )
    return bool(cursor.fetchone())


def upgrade(conn):
    cursor = conn.cursor()
    try:
        # 1. Multi-Factor Authentication columns on users table
        if not _column(cursor, "users", "mfa_enabled"):
            cursor.execute("ALTER TABLE users ADD COLUMN mfa_enabled BOOLEAN NOT NULL DEFAULT FALSE")
        if not _column(cursor, "users", "mfa_secret_encrypted"):
            cursor.execute("ALTER TABLE users ADD COLUMN mfa_secret_encrypted VARCHAR(512) NULL")
        if not _column(cursor, "users", "mfa_backup_codes_hash"):
            cursor.execute("ALTER TABLE users ADD COLUMN mfa_backup_codes_hash JSON NULL")
        if not _column(cursor, "users", "mfa_enrolled_at"):
            cursor.execute("ALTER TABLE users ADD COLUMN mfa_enrolled_at DATETIME NULL")

        # 2. Additive columns for AES-256-GCM encrypted sensitive fields on employees
        if not _column(cursor, "employees", "bank_account_encrypted"):
            cursor.execute("ALTER TABLE employees ADD COLUMN bank_account_encrypted TEXT NULL")
        if not _column(cursor, "employees", "bank_ifsc_encrypted"):
            cursor.execute("ALTER TABLE employees ADD COLUMN bank_ifsc_encrypted TEXT NULL")
        if not _column(cursor, "employees", "bank_holder_encrypted"):
            cursor.execute("ALTER TABLE employees ADD COLUMN bank_holder_encrypted TEXT NULL")
        if not _column(cursor, "employees", "pan_encrypted"):
            cursor.execute("ALTER TABLE employees ADD COLUMN pan_encrypted TEXT NULL")
        if not _column(cursor, "employees", "basic_salary_encrypted"):
            cursor.execute("ALTER TABLE employees ADD COLUMN basic_salary_encrypted TEXT NULL")

        # 3. Cloud storage metadata on employee_documents
        if not _column(cursor, "employee_documents", "storage_backend"):
            cursor.execute("ALTER TABLE employee_documents ADD COLUMN storage_backend VARCHAR(32) NOT NULL DEFAULT 'local'")
        if not _column(cursor, "employee_documents", "storage_key"):
            cursor.execute("ALTER TABLE employee_documents ADD COLUMN storage_key VARCHAR(512) NULL")
        if not _column(cursor, "employee_documents", "file_checksum"):
            cursor.execute("ALTER TABLE employee_documents ADD COLUMN file_checksum CHAR(64) NULL")

        # 4. Composite audit indexing for fast tenant compliance reporting
        if not _index(cursor, "audit_events", "idx_audit_action_time"):
            cursor.execute("ALTER TABLE audit_events ADD INDEX idx_audit_action_time (tenant_id, action, created_at)")
        if not _index(cursor, "audit_events", "idx_audit_actor"):
            cursor.execute("ALTER TABLE audit_events ADD INDEX idx_audit_actor (tenant_id, actor_id, created_at)")

        conn.commit()
    finally:
        cursor.close()
