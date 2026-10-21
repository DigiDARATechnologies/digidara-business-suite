-- Tenant-specific lead field, source and stage presentation settings. Safe to re-run.
SET NAMES utf8mb4;

DROP PROCEDURE IF EXISTS lead_custom_add_column_if_missing;
DELIMITER $$
CREATE PROCEDURE lead_custom_add_column_if_missing(
    IN p_table VARCHAR(64), IN p_column VARCHAR(64), IN p_definition TEXT
)
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = p_table AND COLUMN_NAME = p_column
    ) THEN
        SET @ddl = CONCAT('ALTER TABLE `', p_table, '` ADD COLUMN `', p_column, '` ', p_definition);
        PREPARE statement FROM @ddl;
        EXECUTE statement;
        DEALLOCATE PREPARE statement;
    END IF;
END$$
DELIMITER ;

CALL lead_custom_add_column_if_missing('company_settings', 'lead_customization_json', 'LONGTEXT NULL');
CALL lead_custom_add_column_if_missing('leads', 'lead_type', 'VARCHAR(120) NOT NULL DEFAULT ''Unclassified''');
CALL lead_custom_add_column_if_missing('leads', 'lead_type_status', 'VARCHAR(30) NOT NULL DEFAULT ''pending''');
CALL lead_custom_add_column_if_missing('leads', 'lead_type_error', 'VARCHAR(255) NULL');
CALL lead_custom_add_column_if_missing('leads', 'lead_type_classified_at', 'DATETIME NULL');
CALL lead_custom_add_column_if_missing('leads', 'custom_fields_json', 'LONGTEXT NULL');
CALL lead_custom_add_column_if_missing('leads', 'lead_form_key', 'VARCHAR(40) NULL');

-- Source keys remain stable and tenant-defined. Retired/historical values stay valid.
DROP PROCEDURE IF EXISTS lead_custom_drop_check_if_exists;
DELIMITER $$
CREATE PROCEDURE lead_custom_drop_check_if_exists(IN p_table VARCHAR(64), IN p_constraint VARCHAR(64))
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.TABLE_CONSTRAINTS
        WHERE CONSTRAINT_SCHEMA = DATABASE() AND TABLE_NAME = p_table
          AND CONSTRAINT_NAME = p_constraint AND CONSTRAINT_TYPE = 'CHECK'
    ) THEN
        SET @ddl = CONCAT('ALTER TABLE `', p_table, '` DROP CHECK `', p_constraint, '`');
        PREPARE statement FROM @ddl;
        EXECUTE statement;
        DEALLOCATE PREPARE statement;
    END IF;
END$$
DELIMITER ;

CALL lead_custom_drop_check_if_exists('leads', 'chk_leads_source');
CALL lead_custom_drop_check_if_exists('leads', 'chk_leads_category');
CALL lead_custom_drop_check_if_exists('leads', 'chk_leads_status');
DROP PROCEDURE IF EXISTS lead_custom_drop_check_if_exists;
DROP PROCEDURE IF EXISTS lead_custom_add_column_if_missing;
