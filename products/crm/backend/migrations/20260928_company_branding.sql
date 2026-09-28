-- Tenant company branding. Safe to re-run.
SET NAMES utf8mb4;

ALTER TABLE company_settings
    MODIFY COLUMN logo_url MEDIUMTEXT NULL;
