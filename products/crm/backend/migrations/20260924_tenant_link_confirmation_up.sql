-- Product-link confirmation (multi-tenant onboarding, Phase A).
-- Back up the database first; run once after migrations/20260918_tenant_sync_mapping.sql.
--
-- Why: an inbound lead from a product tenant with no mapping row used to fall
-- back to the legacy CRM tenant, so with more than one CRM customer every
-- unmapped customer's leads leaked into tenant 1. A link between a Voice AI /
-- Chatbot tenant and a CRM tenant is now discovered by matching the source's
-- owner email to a CRM admin and only routes leads once that CRM tenant's admin
-- approves it (status 'active'). Existing rows keep working: they backfill to
-- 'active'.
--
-- Idempotent (safe to re-run).
SET NAMES utf8mb4;

DELIMITER $$
DROP PROCEDURE IF EXISTS p20260924_add_link_column$$
CREATE PROCEDURE p20260924_add_link_column(IN column_name_value VARCHAR(64), IN column_definition TEXT)
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'tenant_sync_sources' AND COLUMN_NAME = column_name_value
    ) THEN
        SET @statement = CONCAT('ALTER TABLE tenant_sync_sources ADD COLUMN `', column_name_value, '` ', column_definition);
        PREPARE prepared_statement FROM @statement; EXECUTE prepared_statement; DEALLOCATE PREPARE prepared_statement;
    END IF;
END$$
DELIMITER ;

CALL p20260924_add_link_column('status', "VARCHAR(20) NOT NULL DEFAULT 'active'");
CALL p20260924_add_link_column('owner_email', 'VARCHAR(190) NULL');
CALL p20260924_add_link_column('confirmed_by', 'INT UNSIGNED NULL');
CALL p20260924_add_link_column('confirmed_at', 'DATETIME NULL');

DROP PROCEDURE IF EXISTS p20260924_add_link_column;
