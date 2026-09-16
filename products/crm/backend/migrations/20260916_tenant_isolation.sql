-- Phase 1 tenant-isolation retrofit. This migration MUST be run against the
-- existing production/dev database, with a fresh backup taken first, BEFORE
-- deploying the Phase 1 backend code. The Phase 1 SQLAlchemy models now
-- declare `tenant_id` as NOT NULL (with a FOREIGN KEY to `tenants`) on every
-- table listed below, and the backend will fail to start (or error on first
-- query) against a database that has not yet run this script. schema.sql
-- only covers a fresh install; this file brings an existing database that
-- already has data up to the same shape, table by table, in strict order:
-- add the nullable column, backfill it, then tighten it to NOT NULL and
-- attach the foreign key. Safe to re-run: every step is guarded by an
-- information_schema existence check.
SET NAMES utf8mb4;

DELIMITER $$
DROP PROCEDURE IF EXISTS tenant_iso_add_column_if_missing$$
CREATE PROCEDURE tenant_iso_add_column_if_missing(IN table_name_value VARCHAR(64), IN column_name_value VARCHAR(64), IN column_definition TEXT)
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = table_name_value AND COLUMN_NAME = column_name_value
    ) THEN
        SET @statement = CONCAT('ALTER TABLE `', table_name_value, '` ADD COLUMN `', column_name_value, '` ', column_definition);
        PREPARE prepared_statement FROM @statement;
        EXECUTE prepared_statement;
        DEALLOCATE PREPARE prepared_statement;
    END IF;
END$$

DROP PROCEDURE IF EXISTS tenant_iso_modify_not_null_if_nullable$$
CREATE PROCEDURE tenant_iso_modify_not_null_if_nullable(IN table_name_value VARCHAR(64), IN column_name_value VARCHAR(64), IN column_definition TEXT)
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = table_name_value AND COLUMN_NAME = column_name_value AND IS_NULLABLE = 'YES'
    ) THEN
        SET @statement = CONCAT('ALTER TABLE `', table_name_value, '` MODIFY COLUMN `', column_name_value, '` ', column_definition);
        PREPARE prepared_statement FROM @statement;
        EXECUTE prepared_statement;
        DEALLOCATE PREPARE prepared_statement;
    END IF;
END$$

DROP PROCEDURE IF EXISTS tenant_iso_add_fk_if_missing$$
CREATE PROCEDURE tenant_iso_add_fk_if_missing(IN table_name_value VARCHAR(64), IN constraint_name_value VARCHAR(64), IN fk_clause TEXT)
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.TABLE_CONSTRAINTS
        WHERE CONSTRAINT_SCHEMA = DATABASE() AND TABLE_NAME = table_name_value AND CONSTRAINT_NAME = constraint_name_value AND CONSTRAINT_TYPE = 'FOREIGN KEY'
    ) THEN
        SET @statement = CONCAT('ALTER TABLE `', table_name_value, '` ADD CONSTRAINT `', constraint_name_value, '` ', fk_clause);
        PREPARE prepared_statement FROM @statement;
        EXECUTE prepared_statement;
        DEALLOCATE PREPARE prepared_statement;
    END IF;
END$$

DROP PROCEDURE IF EXISTS tenant_iso_add_index_if_missing$$
CREATE PROCEDURE tenant_iso_add_index_if_missing(IN table_name_value VARCHAR(64), IN index_name_value VARCHAR(64), IN alter_statement TEXT)
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = table_name_value AND INDEX_NAME = index_name_value
    ) THEN
        SET @statement = alter_statement;
        PREPARE prepared_statement FROM @statement;
        EXECUTE prepared_statement;
        DEALLOCATE PREPARE prepared_statement;
    END IF;
END$$
DELIMITER ;

-- ============================================================
-- Step 1: tenants table + the stable legacy tenant (id = 1) that every
-- pre-existing row in this database is backfilled onto below.
-- ============================================================
CREATE TABLE IF NOT EXISTS tenants (
    id         INT UNSIGNED NOT NULL AUTO_INCREMENT,
    name       VARCHAR(190) NOT NULL,
    slug       VARCHAR(190) NOT NULL,
    status     VARCHAR(20) NOT NULL DEFAULT 'active',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    UNIQUE KEY uq_tenants_slug (slug)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT IGNORE INTO tenants (id, name, slug, status) VALUES (1, 'Digidara Legacy', 'digidara-legacy', 'active');

-- ============================================================
-- Step 2: add tenant_id as NULLable to every tenant-scoped table (so the
-- backfill in Step 3 has somewhere to write before Step 4 tightens it).
-- ============================================================
CALL tenant_iso_add_column_if_missing('users', 'tenant_id', 'INT UNSIGNED NULL');
CALL tenant_iso_add_column_if_missing('login_otp_challenges', 'tenant_id', 'INT UNSIGNED NULL');
CALL tenant_iso_add_column_if_missing('leads', 'tenant_id', 'INT UNSIGNED NULL');
CALL tenant_iso_add_column_if_missing('ai_followup_history', 'tenant_id', 'INT UNSIGNED NULL');
CALL tenant_iso_add_column_if_missing('ai_followup_templates', 'tenant_id', 'INT UNSIGNED NULL');
CALL tenant_iso_add_column_if_missing('ai_followup_prompt_logs', 'tenant_id', 'INT UNSIGNED NULL');
CALL tenant_iso_add_column_if_missing('customers', 'tenant_id', 'INT UNSIGNED NULL');
CALL tenant_iso_add_column_if_missing('tasks', 'tenant_id', 'INT UNSIGNED NULL');
CALL tenant_iso_add_column_if_missing('meeting_invites', 'tenant_id', 'INT UNSIGNED NULL');
CALL tenant_iso_add_column_if_missing('customer_notes', 'tenant_id', 'INT UNSIGNED NULL');
CALL tenant_iso_add_column_if_missing('customer_documents', 'tenant_id', 'INT UNSIGNED NULL');
CALL tenant_iso_add_column_if_missing('saved_views', 'tenant_id', 'INT UNSIGNED NULL');
CALL tenant_iso_add_column_if_missing('courses', 'tenant_id', 'INT UNSIGNED NULL');
CALL tenant_iso_add_column_if_missing('batches', 'tenant_id', 'INT UNSIGNED NULL');
CALL tenant_iso_add_column_if_missing('students', 'tenant_id', 'INT UNSIGNED NULL');
CALL tenant_iso_add_column_if_missing('ai_interactions', 'tenant_id', 'INT UNSIGNED NULL');
CALL tenant_iso_add_column_if_missing('ai_action_logs', 'tenant_id', 'INT UNSIGNED NULL');
CALL tenant_iso_add_column_if_missing('workflow_rules', 'tenant_id', 'INT UNSIGNED NULL');
CALL tenant_iso_add_column_if_missing('workflow_rule_runs', 'tenant_id', 'INT UNSIGNED NULL');
CALL tenant_iso_add_column_if_missing('campaigns', 'tenant_id', 'INT UNSIGNED NULL');
CALL tenant_iso_add_column_if_missing('campaign_recipients', 'tenant_id', 'INT UNSIGNED NULL');
CALL tenant_iso_add_column_if_missing('whatsapp_templates', 'tenant_id', 'INT UNSIGNED NULL');
CALL tenant_iso_add_column_if_missing('message_events', 'tenant_id', 'INT UNSIGNED NULL');
CALL tenant_iso_add_column_if_missing('message_logs', 'tenant_id', 'INT UNSIGNED NULL');
CALL tenant_iso_add_column_if_missing('communication_summaries', 'tenant_id', 'INT UNSIGNED NULL');
CALL tenant_iso_add_column_if_missing('activity_log', 'tenant_id', 'INT UNSIGNED NULL');
CALL tenant_iso_add_column_if_missing('notifications', 'tenant_id', 'INT UNSIGNED NULL');
CALL tenant_iso_add_column_if_missing('company_settings', 'tenant_id', 'INT UNSIGNED NULL');
CALL tenant_iso_add_column_if_missing('integrations', 'tenant_id', 'INT UNSIGNED NULL');

-- ============================================================
-- Step 3: backfill every existing row onto the legacy tenant (id = 1).
-- Harmless / idempotent on a re-run: rows already backfilled (or already
-- NOT NULL from a prior run of this script) simply match zero rows here.
-- ============================================================
UPDATE users SET tenant_id = 1 WHERE tenant_id IS NULL;
UPDATE login_otp_challenges SET tenant_id = 1 WHERE tenant_id IS NULL;
UPDATE leads SET tenant_id = 1 WHERE tenant_id IS NULL;
UPDATE ai_followup_history SET tenant_id = 1 WHERE tenant_id IS NULL;
UPDATE ai_followup_templates SET tenant_id = 1 WHERE tenant_id IS NULL;
UPDATE ai_followup_prompt_logs SET tenant_id = 1 WHERE tenant_id IS NULL;
UPDATE customers SET tenant_id = 1 WHERE tenant_id IS NULL;
UPDATE tasks SET tenant_id = 1 WHERE tenant_id IS NULL;
UPDATE meeting_invites SET tenant_id = 1 WHERE tenant_id IS NULL;
UPDATE customer_notes SET tenant_id = 1 WHERE tenant_id IS NULL;
UPDATE customer_documents SET tenant_id = 1 WHERE tenant_id IS NULL;
UPDATE saved_views SET tenant_id = 1 WHERE tenant_id IS NULL;
UPDATE courses SET tenant_id = 1 WHERE tenant_id IS NULL;
UPDATE batches SET tenant_id = 1 WHERE tenant_id IS NULL;
UPDATE students SET tenant_id = 1 WHERE tenant_id IS NULL;
UPDATE ai_interactions SET tenant_id = 1 WHERE tenant_id IS NULL;
UPDATE ai_action_logs SET tenant_id = 1 WHERE tenant_id IS NULL;
UPDATE workflow_rules SET tenant_id = 1 WHERE tenant_id IS NULL;
UPDATE workflow_rule_runs SET tenant_id = 1 WHERE tenant_id IS NULL;
UPDATE campaigns SET tenant_id = 1 WHERE tenant_id IS NULL;
UPDATE campaign_recipients SET tenant_id = 1 WHERE tenant_id IS NULL;
UPDATE whatsapp_templates SET tenant_id = 1 WHERE tenant_id IS NULL;
UPDATE message_events SET tenant_id = 1 WHERE tenant_id IS NULL;
UPDATE message_logs SET tenant_id = 1 WHERE tenant_id IS NULL;
UPDATE communication_summaries SET tenant_id = 1 WHERE tenant_id IS NULL;
UPDATE activity_log SET tenant_id = 1 WHERE tenant_id IS NULL;
UPDATE notifications SET tenant_id = 1 WHERE tenant_id IS NULL;
UPDATE company_settings SET tenant_id = 1 WHERE tenant_id IS NULL;
UPDATE integrations SET tenant_id = 1 WHERE tenant_id IS NULL;

-- ============================================================
-- Step 4: tighten tenant_id to NOT NULL and attach the FK to tenants(id).
-- Each pair is guarded: MODIFY only fires while the column is still
-- nullable, and ADD CONSTRAINT only fires while the FK does not yet exist.
-- ============================================================
CALL tenant_iso_modify_not_null_if_nullable('users', 'tenant_id', 'INT UNSIGNED NOT NULL');
CALL tenant_iso_add_fk_if_missing('users', 'fk_users_tenant', 'FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT');

CALL tenant_iso_modify_not_null_if_nullable('login_otp_challenges', 'tenant_id', 'INT UNSIGNED NOT NULL');
CALL tenant_iso_add_fk_if_missing('login_otp_challenges', 'fk_login_otp_challenges_tenant', 'FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT');

CALL tenant_iso_modify_not_null_if_nullable('leads', 'tenant_id', 'INT UNSIGNED NOT NULL');
CALL tenant_iso_add_fk_if_missing('leads', 'fk_leads_tenant', 'FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT');

CALL tenant_iso_modify_not_null_if_nullable('ai_followup_history', 'tenant_id', 'INT UNSIGNED NOT NULL');
CALL tenant_iso_add_fk_if_missing('ai_followup_history', 'fk_ai_followup_history_tenant', 'FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT');

CALL tenant_iso_modify_not_null_if_nullable('ai_followup_templates', 'tenant_id', 'INT UNSIGNED NOT NULL');
CALL tenant_iso_add_fk_if_missing('ai_followup_templates', 'fk_ai_followup_templates_tenant', 'FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT');

CALL tenant_iso_modify_not_null_if_nullable('ai_followup_prompt_logs', 'tenant_id', 'INT UNSIGNED NOT NULL');
CALL tenant_iso_add_fk_if_missing('ai_followup_prompt_logs', 'fk_ai_followup_prompt_logs_tenant', 'FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT');

CALL tenant_iso_modify_not_null_if_nullable('customers', 'tenant_id', 'INT UNSIGNED NOT NULL');
CALL tenant_iso_add_fk_if_missing('customers', 'fk_customers_tenant', 'FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT');

CALL tenant_iso_modify_not_null_if_nullable('tasks', 'tenant_id', 'INT UNSIGNED NOT NULL');
CALL tenant_iso_add_fk_if_missing('tasks', 'fk_tasks_tenant', 'FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT');

CALL tenant_iso_modify_not_null_if_nullable('meeting_invites', 'tenant_id', 'INT UNSIGNED NOT NULL');
CALL tenant_iso_add_fk_if_missing('meeting_invites', 'fk_meeting_invites_tenant', 'FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT');

CALL tenant_iso_modify_not_null_if_nullable('customer_notes', 'tenant_id', 'INT UNSIGNED NOT NULL');
CALL tenant_iso_add_fk_if_missing('customer_notes', 'fk_customer_notes_tenant', 'FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT');

CALL tenant_iso_modify_not_null_if_nullable('customer_documents', 'tenant_id', 'INT UNSIGNED NOT NULL');
CALL tenant_iso_add_fk_if_missing('customer_documents', 'fk_customer_documents_tenant', 'FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT');

CALL tenant_iso_modify_not_null_if_nullable('saved_views', 'tenant_id', 'INT UNSIGNED NOT NULL');
CALL tenant_iso_add_fk_if_missing('saved_views', 'fk_saved_views_tenant', 'FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT');

CALL tenant_iso_modify_not_null_if_nullable('courses', 'tenant_id', 'INT UNSIGNED NOT NULL');
CALL tenant_iso_add_fk_if_missing('courses', 'fk_courses_tenant', 'FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT');

CALL tenant_iso_modify_not_null_if_nullable('batches', 'tenant_id', 'INT UNSIGNED NOT NULL');
CALL tenant_iso_add_fk_if_missing('batches', 'fk_batches_tenant', 'FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT');

CALL tenant_iso_modify_not_null_if_nullable('students', 'tenant_id', 'INT UNSIGNED NOT NULL');
CALL tenant_iso_add_fk_if_missing('students', 'fk_students_tenant', 'FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT');

CALL tenant_iso_modify_not_null_if_nullable('ai_interactions', 'tenant_id', 'INT UNSIGNED NOT NULL');
CALL tenant_iso_add_fk_if_missing('ai_interactions', 'fk_ai_interactions_tenant', 'FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT');

CALL tenant_iso_modify_not_null_if_nullable('ai_action_logs', 'tenant_id', 'INT UNSIGNED NOT NULL');
CALL tenant_iso_add_fk_if_missing('ai_action_logs', 'fk_ai_action_logs_tenant', 'FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT');

CALL tenant_iso_modify_not_null_if_nullable('workflow_rules', 'tenant_id', 'INT UNSIGNED NOT NULL');
CALL tenant_iso_add_fk_if_missing('workflow_rules', 'fk_workflow_rules_tenant', 'FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT');

CALL tenant_iso_modify_not_null_if_nullable('workflow_rule_runs', 'tenant_id', 'INT UNSIGNED NOT NULL');
CALL tenant_iso_add_fk_if_missing('workflow_rule_runs', 'fk_workflow_rule_runs_tenant', 'FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT');

CALL tenant_iso_modify_not_null_if_nullable('campaigns', 'tenant_id', 'INT UNSIGNED NOT NULL');
CALL tenant_iso_add_fk_if_missing('campaigns', 'fk_campaigns_tenant', 'FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT');

CALL tenant_iso_modify_not_null_if_nullable('campaign_recipients', 'tenant_id', 'INT UNSIGNED NOT NULL');
CALL tenant_iso_add_fk_if_missing('campaign_recipients', 'fk_campaign_recipients_tenant', 'FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT');

CALL tenant_iso_modify_not_null_if_nullable('whatsapp_templates', 'tenant_id', 'INT UNSIGNED NOT NULL');
CALL tenant_iso_add_fk_if_missing('whatsapp_templates', 'fk_whatsapp_templates_tenant', 'FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT');

CALL tenant_iso_modify_not_null_if_nullable('message_events', 'tenant_id', 'INT UNSIGNED NOT NULL');
CALL tenant_iso_add_fk_if_missing('message_events', 'fk_message_events_tenant', 'FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT');

CALL tenant_iso_modify_not_null_if_nullable('message_logs', 'tenant_id', 'INT UNSIGNED NOT NULL');
CALL tenant_iso_add_fk_if_missing('message_logs', 'fk_message_logs_tenant', 'FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT');

CALL tenant_iso_modify_not_null_if_nullable('communication_summaries', 'tenant_id', 'INT UNSIGNED NOT NULL');
CALL tenant_iso_add_fk_if_missing('communication_summaries', 'fk_communication_summaries_tenant', 'FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT');

CALL tenant_iso_modify_not_null_if_nullable('activity_log', 'tenant_id', 'INT UNSIGNED NOT NULL');
CALL tenant_iso_add_fk_if_missing('activity_log', 'fk_activity_log_tenant', 'FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT');

CALL tenant_iso_modify_not_null_if_nullable('notifications', 'tenant_id', 'INT UNSIGNED NOT NULL');
CALL tenant_iso_add_fk_if_missing('notifications', 'fk_notifications_tenant', 'FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT');

CALL tenant_iso_modify_not_null_if_nullable('company_settings', 'tenant_id', 'INT UNSIGNED NOT NULL');
CALL tenant_iso_add_fk_if_missing('company_settings', 'fk_company_settings_tenant', 'FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT');

CALL tenant_iso_modify_not_null_if_nullable('integrations', 'tenant_id', 'INT UNSIGNED NOT NULL');
CALL tenant_iso_add_fk_if_missing('integrations', 'fk_integrations_tenant', 'FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT');

-- ============================================================
-- Step 5: composite indexes that pair tenant_id with the columns the app's
-- hottest per-tenant queries already filter/sort by.
-- ============================================================
CALL tenant_iso_add_index_if_missing('leads', 'idx_leads_tenant_status', 'ALTER TABLE `leads` ADD KEY `idx_leads_tenant_status` (`tenant_id`, `status`)');
CALL tenant_iso_add_index_if_missing('leads', 'idx_leads_tenant_assigned', 'ALTER TABLE `leads` ADD KEY `idx_leads_tenant_assigned` (`tenant_id`, `assigned_to`)');
CALL tenant_iso_add_index_if_missing('customers', 'idx_customers_tenant_status', 'ALTER TABLE `customers` ADD KEY `idx_customers_tenant_status` (`tenant_id`, `status`)');
CALL tenant_iso_add_index_if_missing('activity_log', 'idx_activity_log_tenant_created', 'ALTER TABLE `activity_log` ADD KEY `idx_activity_log_tenant_created` (`tenant_id`, `created_at`)');
CALL tenant_iso_add_index_if_missing('notifications', 'idx_notifications_tenant_user', 'ALTER TABLE `notifications` ADD KEY `idx_notifications_tenant_user` (`tenant_id`, `user_id`)');

-- ============================================================
-- Step 6: company_settings gets a UNIQUE index on tenant_id (one settings
-- row per tenant), not just a plain lookup index.
-- ============================================================
CALL tenant_iso_add_index_if_missing('company_settings', 'uq_company_settings_tenant', 'ALTER TABLE `company_settings` ADD UNIQUE KEY `uq_company_settings_tenant` (`tenant_id`)');

-- ============================================================
-- Step 7: drop the helper procedures - they are one-shot migration tooling,
-- not something the running application should ever call.
-- ============================================================
DROP PROCEDURE IF EXISTS tenant_iso_add_index_if_missing;
DROP PROCEDURE IF EXISTS tenant_iso_add_fk_if_missing;
DROP PROCEDURE IF EXISTS tenant_iso_modify_not_null_if_nullable;
DROP PROCEDURE IF EXISTS tenant_iso_add_column_if_missing;
