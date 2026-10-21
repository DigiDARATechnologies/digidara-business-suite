-- Lead pipeline stages are configured per tenant. The legacy fixed-value
-- constraint prevents valid custom stages from being persisted.
-- Safe to re-run on MySQL 8.
SET NAMES utf8mb4;

DROP PROCEDURE IF EXISTS drop_legacy_lead_status_check;
DELIMITER $$
CREATE PROCEDURE drop_legacy_lead_status_check()
BEGIN
    IF EXISTS (
        SELECT 1
        FROM information_schema.TABLE_CONSTRAINTS
        WHERE CONSTRAINT_SCHEMA = DATABASE()
          AND TABLE_NAME = 'leads'
          AND CONSTRAINT_NAME = 'chk_leads_status'
          AND CONSTRAINT_TYPE = 'CHECK'
    ) THEN
        ALTER TABLE leads DROP CHECK chk_leads_status;
    END IF;
END$$
DELIMITER ;

CALL drop_legacy_lead_status_check();
DROP PROCEDURE IF EXISTS drop_legacy_lead_status_check;
