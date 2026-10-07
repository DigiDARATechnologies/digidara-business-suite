-- Run against the CRM database after taking a backup. Safe to rerun.
-- Additive only: no tenant settings or historical records are rewritten.
DELIMITER $$
DROP PROCEDURE IF EXISTS migrate_tenant_custom_values_20261006$$
CREATE PROCEDURE migrate_tenant_custom_values_20261006()
BEGIN
  IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = DATABASE() AND table_name = 'customers' AND column_name = 'custom_fields_json') THEN
    ALTER TABLE customers ADD COLUMN custom_fields_json LONGTEXT NULL;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = DATABASE() AND table_name = 'tasks' AND column_name = 'custom_fields_json') THEN
    ALTER TABLE tasks ADD COLUMN custom_fields_json LONGTEXT NULL;
  END IF;
END$$
DELIMITER ;
CALL migrate_tenant_custom_values_20261006();
DROP PROCEDURE migrate_tenant_custom_values_20261006;
