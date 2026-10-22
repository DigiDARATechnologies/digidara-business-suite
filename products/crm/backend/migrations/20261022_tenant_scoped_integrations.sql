-- Allow every tenant to configure its own channel credentials for an agency.
-- Safe to re-run on MySQL 8.
SET NAMES utf8mb4;

DROP PROCEDURE IF EXISTS scope_integrations_to_tenant;
DELIMITER $$
CREATE PROCEDURE scope_integrations_to_tenant()
BEGIN
    IF EXISTS (
        SELECT 1
        FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = 'integrations'
          AND INDEX_NAME = 'uq_integrations_agency_type'
    ) THEN
        ALTER TABLE integrations DROP INDEX uq_integrations_agency_type;
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = 'integrations'
          AND INDEX_NAME = 'uq_integrations_tenant_agency_type'
    ) THEN
        ALTER TABLE integrations
            ADD UNIQUE KEY uq_integrations_tenant_agency_type (tenant_id, agency_id, type);
    END IF;
END$$
DELIMITER ;

CALL scope_integrations_to_tenant();
DROP PROCEDURE IF EXISTS scope_integrations_to_tenant;
