-- Tenant-scoped roles and permissions (multi-tenant onboarding, Phase A).
-- Back up the database first; run once against a database that has already
-- run migrations/20260916_tenant_isolation.sql (which created `tenants`).
--
-- Why: `roles` and `role_permissions` were global, so an admin of tenant B
-- could rewrite tenant A's Staff permissions (PUT /api/settings/permissions/
-- staff) and two tenants could not both define a custom role with the same
-- name. Both tables now carry tenant_id; uniqueness is per tenant.
--
-- Existing rows backfill to the legacy tenant (id 1). Every OTHER existing
-- tenant gets a copy of tenant 1's current roles/permissions, so nobody's
-- access changes when this runs.
--
-- Idempotent (safe to re-run).
SET NAMES utf8mb4;

DELIMITER $$
DROP PROCEDURE IF EXISTS p20260924_add_tenant_column$$
CREATE PROCEDURE p20260924_add_tenant_column(IN table_name_value VARCHAR(64))
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = table_name_value AND COLUMN_NAME = 'tenant_id'
    ) THEN
        SET @statement = CONCAT('ALTER TABLE `', table_name_value, '` ADD COLUMN tenant_id INT UNSIGNED NOT NULL DEFAULT 1 AFTER id');
        PREPARE prepared_statement FROM @statement; EXECUTE prepared_statement; DEALLOCATE PREPARE prepared_statement;
        SET @statement = CONCAT('ALTER TABLE `', table_name_value, '` ADD CONSTRAINT `fk_', table_name_value, '_tenant` FOREIGN KEY (tenant_id) REFERENCES tenants(id)');
        PREPARE prepared_statement FROM @statement; EXECUTE prepared_statement; DEALLOCATE PREPARE prepared_statement;
    END IF;
END$$

DROP PROCEDURE IF EXISTS p20260924_swap_unique_key$$
CREATE PROCEDURE p20260924_swap_unique_key(IN table_name_value VARCHAR(64), IN index_name_value VARCHAR(64), IN key_definition TEXT)
BEGIN
    -- Drop the old key only while it does not yet include tenant_id, so a
    -- re-run after the swap is a no-op instead of a drop + recreate.
    IF EXISTS (
        SELECT 1 FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = table_name_value AND INDEX_NAME = index_name_value
    ) AND NOT EXISTS (
        SELECT 1 FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = table_name_value AND INDEX_NAME = index_name_value AND COLUMN_NAME = 'tenant_id'
    ) THEN
        SET @statement = CONCAT('ALTER TABLE `', table_name_value, '` DROP KEY `', index_name_value, '`');
        PREPARE prepared_statement FROM @statement; EXECUTE prepared_statement; DEALLOCATE PREPARE prepared_statement;
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = table_name_value AND INDEX_NAME = index_name_value
    ) THEN
        SET @statement = CONCAT('ALTER TABLE `', table_name_value, '` ADD UNIQUE KEY `', index_name_value, '` ', key_definition);
        PREPARE prepared_statement FROM @statement; EXECUTE prepared_statement; DEALLOCATE PREPARE prepared_statement;
    END IF;
END$$
DELIMITER ;

CALL p20260924_add_tenant_column('roles');
CALL p20260924_add_tenant_column('role_permissions');
CALL p20260924_swap_unique_key('roles', 'uq_roles_tenant_key', '(tenant_id, `key`)');
CALL p20260924_swap_unique_key('role_permissions', 'uq_role_permissions_scope', '(tenant_id, role, page_key, action)');

-- The old single-column unique key on roles was named uq_roles_key.
SET @has_old_roles_key = (
    SELECT COUNT(*) FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'roles' AND INDEX_NAME = 'uq_roles_key'
);
SET @statement = IF(@has_old_roles_key > 0, 'ALTER TABLE roles DROP KEY uq_roles_key', 'SELECT 1');
PREPARE prepared_statement FROM @statement; EXECUTE prepared_statement; DEALLOCATE PREPARE prepared_statement;

-- Every other existing tenant starts from a copy of tenant 1's configuration.
INSERT IGNORE INTO roles (tenant_id, `key`, label, description, is_system, is_active)
SELECT t.id, r.`key`, r.label, r.description, r.is_system, r.is_active
FROM tenants t JOIN roles r ON r.tenant_id = 1 WHERE t.id <> 1;

INSERT IGNORE INTO role_permissions (tenant_id, role, page_key, action, allowed, updated_by, updated_at)
SELECT t.id, p.role, p.page_key, p.action, p.allowed, NULL, p.updated_at
FROM tenants t JOIN role_permissions p ON p.tenant_id = 1 WHERE t.id <> 1;

DROP PROCEDURE IF EXISTS p20260924_add_tenant_column;
DROP PROCEDURE IF EXISTS p20260924_swap_unique_key;
