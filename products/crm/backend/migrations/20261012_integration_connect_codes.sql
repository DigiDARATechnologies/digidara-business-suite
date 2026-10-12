-- One-time manual workspace linking (Settings -> Connected products).
-- Back up the database first; run once after 20260918_tenant_sync_mapping.sql.
--
-- 1. integration_connect_codes -- single-use, short-lived codes a CRM admin
--    generates so a source product's admin (Voice AI) can link their own
--    workspace to this CRM tenant. Only the SHA-256 hash is stored.
-- 2. tenant_sync_sources.source_tenant_name -- display-only workspace name
--    reported by the source product when the link is made.
--
-- Idempotent (safe to re-run).
SET NAMES utf8mb4;

CREATE TABLE IF NOT EXISTS integration_connect_codes (
    id             INT UNSIGNED NOT NULL AUTO_INCREMENT,
    crm_tenant_id  INT UNSIGNED NOT NULL,
    source_system  VARCHAR(40) NOT NULL,
    code_hash      CHAR(64) NOT NULL,
    created_by     INT UNSIGNED NULL,
    expires_at     DATETIME NOT NULL,
    used_at        DATETIME NULL,
    created_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    UNIQUE KEY uq_integration_connect_codes_hash (code_hash),
    KEY idx_integration_connect_codes_tenant (crm_tenant_id, source_system),
    CONSTRAINT fk_integration_connect_codes_tenant FOREIGN KEY (crm_tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

SET @has_name = (
    SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'tenant_sync_sources' AND COLUMN_NAME = 'source_tenant_name'
);
SET @statement = IF(@has_name = 0,
    'ALTER TABLE tenant_sync_sources ADD COLUMN source_tenant_name VARCHAR(190) NULL AFTER source_tenant_id',
    'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;
