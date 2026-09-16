-- Phase 3 of the tenant-isolation rollout: inbound sync tenant mapping.
-- Back up the database first; run this once against an existing database
-- that has already run migrations/20260916_tenant_isolation.sql and
-- migrations/20260917_tenant_query_scoping.sql.
--
-- 1. New tenant_sync_sources table -- maps a voice-ai/web-chatbot tenant id
--    to the CRM tenant its synced leads belong to. Empty until mapping
--    rows are provisioned for a real second tenant; until then, every
--    incoming sync payload falls back to the legacy CRM tenant, i.e. this
--    migration is a behavioral no-op for the current single-tenant setup.
--    See routes/integrations.py::resolve_crm_tenant.
--
-- 2. leads.uq_leads_source_external widens from (source_system, external_id)
--    to (tenant_id, source_system, external_id) -- fixes a real bug: two
--    different tenants' leads with the same (source_system, external_id)
--    would otherwise collide into a single Lead row.
--
-- Idempotent (safe to re-run).
SET NAMES utf8mb4;

CREATE TABLE IF NOT EXISTS tenant_sync_sources (
    id               INT UNSIGNED NOT NULL AUTO_INCREMENT,
    crm_tenant_id    INT UNSIGNED NOT NULL,
    source_system    VARCHAR(40) NOT NULL,
    source_tenant_id VARCHAR(190) NOT NULL,
    created_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    UNIQUE KEY uq_tenant_sync_source (source_system, source_tenant_id),
    KEY idx_tenant_sync_sources_crm_tenant (crm_tenant_id),
    CONSTRAINT fk_tenant_sync_sources_tenant FOREIGN KEY (crm_tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

DELIMITER $$
DROP PROCEDURE IF EXISTS phase3_drop_key_if_exists$$
CREATE PROCEDURE phase3_drop_key_if_exists(IN table_name_value VARCHAR(64), IN index_name_value VARCHAR(64))
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = table_name_value AND INDEX_NAME = index_name_value
    ) THEN
        SET @statement = CONCAT('ALTER TABLE `', table_name_value, '` DROP KEY `', index_name_value, '`');
        PREPARE prepared_statement FROM @statement;
        EXECUTE prepared_statement;
        DEALLOCATE PREPARE prepared_statement;
    END IF;
END$$

DROP PROCEDURE IF EXISTS phase3_add_key_if_missing$$
CREATE PROCEDURE phase3_add_key_if_missing(IN table_name_value VARCHAR(64), IN index_name_value VARCHAR(64), IN key_definition TEXT)
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = table_name_value AND INDEX_NAME = index_name_value
    ) THEN
        SET @statement = CONCAT('ALTER TABLE `', table_name_value, '` ADD UNIQUE KEY `', index_name_value, '` ', key_definition);
        PREPARE prepared_statement FROM @statement;
        EXECUTE prepared_statement;
        DEALLOCATE PREPARE prepared_statement;
    END IF;
END$$
DELIMITER ;

-- Widen the leads dedup key. This only fires if the existing index is
-- still the narrow (source_system, external_id) shape -- comparing the
-- actual indexed columns, not just the name, so re-running this migration
-- after it has already widened the key is a safe no-op instead of an
-- unnecessary drop+recreate.
SET @needs_widening = (
    SELECT COUNT(*) FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'leads' AND INDEX_NAME = 'uq_leads_source_external'
) - (
    SELECT COUNT(*) FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'leads' AND INDEX_NAME = 'uq_leads_source_external' AND COLUMN_NAME = 'tenant_id'
);
CALL phase3_drop_key_if_exists('leads', IF(@needs_widening > 0, 'uq_leads_source_external', 'noop_key_that_does_not_exist'));
CALL phase3_add_key_if_missing('leads', 'uq_leads_source_external', '(tenant_id, source_system, external_id)');

DROP PROCEDURE IF EXISTS phase3_drop_key_if_exists;
DROP PROCEDURE IF EXISTS phase3_add_key_if_missing;
