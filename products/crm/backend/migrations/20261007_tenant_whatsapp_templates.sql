-- Tenant-specific WhatsApp template lifecycle. Additive and reversible.
-- Apply after 20260916_tenant_isolation.sql and 20260910_whatsapp_campaign_management.sql.
SET NAMES utf8mb4;

DELIMITER $$
DROP PROCEDURE IF EXISTS wa_template_add_column_if_missing$$
CREATE PROCEDURE wa_template_add_column_if_missing(IN column_name_value VARCHAR(64), IN column_definition TEXT)
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'whatsapp_templates' AND COLUMN_NAME = column_name_value
    ) THEN
        SET @statement = CONCAT('ALTER TABLE whatsapp_templates ADD COLUMN `', column_name_value, '` ', column_definition);
        PREPARE prepared_statement FROM @statement;
        EXECUTE prepared_statement;
        DEALLOCATE PREPARE prepared_statement;
    END IF;
END$$
DELIMITER ;

CALL wa_template_add_column_if_missing('source', 'VARCHAR(40) NOT NULL DEFAULT ''meta''');
CALL wa_template_add_column_if_missing('blueprint_key', 'VARCHAR(100) NULL');
CALL wa_template_add_column_if_missing('waba_id', 'VARCHAR(190) NULL');
CALL wa_template_add_column_if_missing('rejection_reason', 'TEXT NULL');
CALL wa_template_add_column_if_missing('sample_values', 'JSON NULL');
CALL wa_template_add_column_if_missing('sample_media_handle', 'TEXT NULL');
CALL wa_template_add_column_if_missing('sample_media_filename', 'VARCHAR(255) NULL');
CALL wa_template_add_column_if_missing('is_campaign_eligible', 'TINYINT(1) NOT NULL DEFAULT 1');
CALL wa_template_add_column_if_missing('submitted_at', 'DATETIME NULL');
CALL wa_template_add_column_if_missing('created_by', 'INT NULL');

CREATE TABLE IF NOT EXISTS whatsapp_template_triggers (
    id INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id INT UNSIGNED NOT NULL,
    event_key VARCHAR(80) NOT NULL,
    enabled TINYINT(1) NOT NULL DEFAULT 0,
    template_id INT UNSIGNED NULL,
    variable_mapping JSON NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_whatsapp_trigger_tenant_event (tenant_id, event_key),
    KEY idx_whatsapp_trigger_tenant (tenant_id),
    KEY idx_whatsapp_trigger_template (template_id),
    CONSTRAINT fk_whatsapp_trigger_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE CASCADE,
    CONSTRAINT fk_whatsapp_trigger_template FOREIGN KEY (template_id) REFERENCES whatsapp_templates(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS whatsapp_template_audit_events (
    id INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id INT UNSIGNED NOT NULL,
    template_id INT UNSIGNED NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    from_status VARCHAR(40) NULL,
    to_status VARCHAR(40) NULL,
    detail JSON NULL,
    created_by INT UNSIGNED NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_whatsapp_template_audit_tenant (tenant_id),
    KEY idx_whatsapp_template_audit_template (template_id),
    CONSTRAINT fk_whatsapp_template_audit_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE CASCADE,
    CONSTRAINT fk_whatsapp_template_audit_template FOREIGN KEY (template_id) REFERENCES whatsapp_templates(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS whatsapp_template_media (
    id INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id INT UNSIGNED NOT NULL,
    template_id INT UNSIGNED NULL,
    filename VARCHAR(255) NOT NULL,
    mime_type VARCHAR(100) NOT NULL,
    meta_handle TEXT NOT NULL,
    purpose VARCHAR(40) NOT NULL DEFAULT 'review_sample',
    created_by INT UNSIGNED NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_whatsapp_template_media_tenant (tenant_id),
    KEY idx_whatsapp_template_media_template (template_id),
    CONSTRAINT fk_whatsapp_template_media_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE CASCADE,
    CONSTRAINT fk_whatsapp_template_media_template FOREIGN KEY (template_id) REFERENCES whatsapp_templates(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX idx_whatsapp_templates_blueprint ON whatsapp_templates (blueprint_key);
CREATE INDEX idx_whatsapp_templates_waba ON whatsapp_templates (waba_id);

DROP PROCEDURE IF EXISTS wa_template_add_column_if_missing;

-- Reversal (only if the feature has not stored production data):
-- DROP TABLE whatsapp_template_media;
-- DROP TABLE whatsapp_template_audit_events;
-- DROP TABLE whatsapp_template_triggers;
-- ALTER TABLE whatsapp_templates DROP COLUMN source, DROP COLUMN blueprint_key,
--   DROP COLUMN waba_id, DROP COLUMN rejection_reason, DROP COLUMN sample_values,
--   DROP COLUMN sample_media_handle, DROP COLUMN sample_media_filename,
--   DROP COLUMN is_campaign_eligible, DROP COLUMN submitted_at, DROP COLUMN created_by;
