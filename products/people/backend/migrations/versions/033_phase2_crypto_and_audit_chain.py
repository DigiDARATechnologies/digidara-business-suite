"""Phase 2E: Per-tenant DEK wrapping table, blind indexes on employees, and hash-chained audit_events."""


def upgrade(conn):
    cursor = conn.cursor()
    try:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS tenant_encryption_keys (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                tenant_id BIGINT NOT NULL,
                key_version VARCHAR(32) NOT NULL,
                wrapped_dek TEXT NOT NULL,
                is_active BOOLEAN NOT NULL DEFAULT TRUE,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_tenant_key_version (tenant_id, key_version),
                CONSTRAINT fk_tek_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)

        for col in ("email_blind_idx", "pan_blind_idx", "phone_blind_idx"):
            cursor.execute(
                "SELECT 1 FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='employees' AND COLUMN_NAME=%s",
                (col,),
            )
            if not cursor.fetchone():
                cursor.execute(f"ALTER TABLE employees ADD COLUMN {col} CHAR(64) NULL")
                cursor.execute(f"ALTER TABLE employees ADD INDEX idx_emp_{col} (tenant_id, {col})")

        for col in ("prev_hash", "entry_hash"):
            cursor.execute(
                "SELECT 1 FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='audit_events' AND COLUMN_NAME=%s",
                (col,),
            )
            if not cursor.fetchone():
                cursor.execute(f"ALTER TABLE audit_events ADD COLUMN {col} CHAR(64) NULL")

        conn.commit()
    finally:
        cursor.close()


def downgrade(conn):
    cursor = conn.cursor()
    try:
        for col in ("entry_hash", "prev_hash"):
            cursor.execute(
                "SELECT 1 FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='audit_events' AND COLUMN_NAME=%s",
                (col,),
            )
            if cursor.fetchone():
                cursor.execute(f"ALTER TABLE audit_events DROP COLUMN {col}")
        for col in ("phone_blind_idx", "pan_blind_idx", "email_blind_idx"):
            cursor.execute(
                "SELECT 1 FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='employees' AND COLUMN_NAME=%s",
                (col,),
            )
            if cursor.fetchone():
                cursor.execute(f"ALTER TABLE employees DROP COLUMN {col}")
        cursor.execute("DROP TABLE IF EXISTS tenant_encryption_keys")
        conn.commit()
    finally:
        cursor.close()
