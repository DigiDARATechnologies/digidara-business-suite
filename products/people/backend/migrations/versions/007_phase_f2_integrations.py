"""Tenant-owned metadata; the only supported legacy secret source has one owner."""


def upgrade(conn):
    cursor = conn.cursor()
    try:
        cursor.execute("""CREATE TABLE IF NOT EXISTS tenant_integrations (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            tenant_id BIGINT NOT NULL,
            integration_type ENUM('hikcentral','whatsapp','email') NOT NULL,
            provider VARCHAR(32) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
            display_name VARCHAR(80) NOT NULL,
            enabled BOOLEAN NOT NULL DEFAULT FALSE,
            status ENUM('DISABLED','CONFIGURED','READY') NOT NULL DEFAULT 'DISABLED',
            config_json JSON NOT NULL,
            secret_ref VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NULL,
            created_by INT NULL,
            updated_by INT NULL,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            UNIQUE KEY uq_integration_type (tenant_id,integration_type),
            UNIQUE KEY uq_integration_scope (tenant_id,id),
            UNIQUE KEY uq_integration_secret_source (secret_ref),
            FOREIGN KEY (tenant_id) REFERENCES tenants(id),
            CHECK (secret_ref IS NULL OR (secret_ref='legacy_hikcentral_env' AND integration_type='hikcentral' AND provider='hikcentral_postgres')),
            CHECK ((integration_type='hikcentral' AND provider='hikcentral_postgres') OR
                   (integration_type='whatsapp' AND provider IN ('whatsapp_cloud','aisensy')) OR
                   (integration_type='email' AND provider='smtp')),
            CHECK (enabled IN (0,1)),
            CHECK (JSON_TYPE(config_json)='OBJECT')
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS tenant_integration_destinations (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            tenant_id BIGINT NOT NULL,
            integration_id BIGINT NOT NULL,
            destination_type ENUM('whatsapp_phone') NOT NULL,
            destination_value VARCHAR(16) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
            label VARCHAR(80) NOT NULL,
            enabled BOOLEAN NOT NULL DEFAULT TRUE,
            verified BOOLEAN NOT NULL DEFAULT FALSE,
            created_by INT NULL,
            updated_by INT NULL,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            UNIQUE KEY uq_destination (tenant_id,integration_id,destination_type,destination_value),
            FOREIGN KEY (tenant_id,integration_id) REFERENCES tenant_integrations(tenant_id,id),
            CHECK (enabled IN (0,1)),
            CHECK (verified IN (0,1))
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""")
        from config import Config
        from services.integration_config import bootstrap_legacy_hikcentral
        bootstrap_legacy_hikcentral(conn, Config.LEGACY_INTEGRATION_OWNER_SLUG)
        conn.commit()
    finally:
        cursor.close()
