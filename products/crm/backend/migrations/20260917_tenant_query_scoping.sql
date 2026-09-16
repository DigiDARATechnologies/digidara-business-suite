-- Phase 2 of the tenant-isolation rollout: query-layer scoping. This
-- migration handles the two schema changes Phase 2's application code
-- depends on. Back up the database first; run this once against an
-- existing database that has already run migrations/20260916_tenant_isolation.sql.
--
-- 1. users.email / users.login_id move from globally-unique to
--    tenant-scoped-unique -- two different tenants may each have their own
--    user with the same email/login_id. (The login endpoint itself still
--    looks up by email/login_id alone, not additionally by tenant --
--    documented, intentional gap: with exactly one tenant today this is a
--    no-op change in practice, and real multi-tenant login disambiguation
--    is out of scope until a second tenant with overlapping emails is
--    actually provisioned. See routes/auth.py::login().)
--
-- 2. company_settings moves from a hard singleton (id always 1, enforced by
--    a CHECK constraint) to one row per tenant. Its `id` column becomes a
--    normal AUTO_INCREMENT primary key so a second tenant's settings row
--    doesn't collide with the first on id=1.
--
-- 3. ai_followup_templates.uq_ai_followup_template_step (temperature,
--    sequence_step) becomes (tenant_id, temperature, sequence_step) --
--    without this, a second tenant's default-template seeding
--    (services/ai_followup_service.py::seed_sequence_templates) would
--    collide with the first tenant's rows on the same (temperature, step).
--
-- Idempotent (safe to re-run), matching the codebase's existing migration
-- convention (see migrations/20260910_whatsapp_campaign_management.sql).
SET NAMES utf8mb4;

DELIMITER $$
DROP PROCEDURE IF EXISTS phase2_drop_key_if_exists$$
CREATE PROCEDURE phase2_drop_key_if_exists(IN table_name_value VARCHAR(64), IN index_name_value VARCHAR(64))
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

DROP PROCEDURE IF EXISTS phase2_add_key_if_missing$$
CREATE PROCEDURE phase2_add_key_if_missing(IN table_name_value VARCHAR(64), IN index_name_value VARCHAR(64), IN key_definition TEXT)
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

-- --------------------------------------------------------------
-- users: tenant-scoped uniqueness
-- --------------------------------------------------------------
CALL phase2_drop_key_if_exists('users', 'uq_users_email');
CALL phase2_drop_key_if_exists('users', 'uq_users_login_id');
CALL phase2_add_key_if_missing('users', 'uq_users_tenant_email', '(tenant_id, email)');
CALL phase2_add_key_if_missing('users', 'uq_users_tenant_login_id', '(tenant_id, login_id)');

-- --------------------------------------------------------------
-- ai_followup_templates: tenant-scoped uniqueness
-- --------------------------------------------------------------
CALL phase2_drop_key_if_exists('ai_followup_templates', 'uq_ai_followup_template_step');
CALL phase2_add_key_if_missing('ai_followup_templates', 'uq_ai_followup_template_step', '(tenant_id, temperature, sequence_step)');

-- --------------------------------------------------------------
-- company_settings: singleton -> one row per tenant
-- --------------------------------------------------------------
DELIMITER $$
DROP PROCEDURE IF EXISTS phase2_drop_check_if_exists$$
CREATE PROCEDURE phase2_drop_check_if_exists(IN table_name_value VARCHAR(64), IN check_name_value VARCHAR(64))
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.TABLE_CONSTRAINTS
        WHERE CONSTRAINT_SCHEMA = DATABASE() AND TABLE_NAME = table_name_value AND CONSTRAINT_NAME = check_name_value AND CONSTRAINT_TYPE = 'CHECK'
    ) THEN
        SET @statement = CONCAT('ALTER TABLE `', table_name_value, '` DROP CHECK `', check_name_value, '`');
        PREPARE prepared_statement FROM @statement;
        EXECUTE prepared_statement;
        DEALLOCATE PREPARE prepared_statement;
    END IF;
END$$
DELIMITER ;

CALL phase2_drop_check_if_exists('company_settings', 'chk_company_settings_single_row');

-- MODIFY COLUMN ... AUTO_INCREMENT is naturally idempotent (re-running it
-- against an already-AUTO_INCREMENT column is a harmless no-op), so no
-- existence-check wrapper is needed here.
ALTER TABLE company_settings MODIFY COLUMN id INT UNSIGNED NOT NULL AUTO_INCREMENT;

DROP PROCEDURE IF EXISTS phase2_drop_key_if_exists;
DROP PROCEDURE IF EXISTS phase2_add_key_if_missing;
DROP PROCEDURE IF EXISTS phase2_drop_check_if_exists;
