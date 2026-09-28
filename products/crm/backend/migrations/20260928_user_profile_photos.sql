-- Tenant user profile photos. Safe to re-run.
SET NAMES utf8mb4;

DROP PROCEDURE IF EXISTS add_column_if_missing;
DELIMITER $$
CREATE PROCEDURE add_column_if_missing(
    IN table_name_in VARCHAR(64),
    IN column_name_in VARCHAR(64),
    IN definition_in TEXT
)
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = table_name_in
          AND COLUMN_NAME = column_name_in
    ) THEN
        SET @statement = CONCAT('ALTER TABLE `', table_name_in, '` ADD COLUMN `', column_name_in, '` ', definition_in);
        PREPARE prepared_statement FROM @statement;
        EXECUTE prepared_statement;
        DEALLOCATE PREPARE prepared_statement;
    END IF;
END$$
DELIMITER ;

CALL add_column_if_missing('users', 'avatar_url', 'MEDIUMTEXT NULL AFTER `avatar_color`');

-- Keep customer export aligned with the tenant role permission matrix.
INSERT IGNORE INTO role_permissions (tenant_id, role, page_key, action, allowed)
SELECT id, 'admin', 'customers', 'export', 1 FROM tenants;

INSERT IGNORE INTO role_permissions (tenant_id, role, page_key, action, allowed)
SELECT id, 'staff', 'customers', 'export', 0 FROM tenants;

DROP PROCEDURE IF EXISTS add_column_if_missing;
