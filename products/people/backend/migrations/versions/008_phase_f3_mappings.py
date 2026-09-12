"""Explicit employee mappings only. Never infer or backfill provider identities."""


def upgrade(conn):
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT 1 FROM information_schema.STATISTICS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='employees' AND INDEX_NAME='uq_employee_tenant_id' LIMIT 1")
        if not cursor.fetchone():
            cursor.execute('CREATE UNIQUE INDEX uq_employee_tenant_id ON employees(tenant_id,id)')
        cursor.execute("""CREATE TABLE IF NOT EXISTS tenant_integration_mappings (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            tenant_id BIGINT NOT NULL,
            integration_id BIGINT NOT NULL,
            entity_type ENUM('employee') NOT NULL,
            external_id VARCHAR(128) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
            local_entity_id INT NOT NULL,
            provider_metadata_json JSON NULL,
            enabled BOOLEAN NOT NULL DEFAULT TRUE,
            created_by INT NULL,
            updated_by INT NULL,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            UNIQUE KEY uq_external_mapping (tenant_id,integration_id,entity_type,external_id),
            FOREIGN KEY (tenant_id,integration_id) REFERENCES tenant_integrations(tenant_id,id),
            FOREIGN KEY (tenant_id,local_entity_id) REFERENCES employees(tenant_id,id),
            CHECK (enabled IN (0,1)),
            CHECK (CHAR_LENGTH(external_id) BETWEEN 1 AND 128),
            CHECK (provider_metadata_json IS NULL)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""")
    finally:
        cursor.close()
