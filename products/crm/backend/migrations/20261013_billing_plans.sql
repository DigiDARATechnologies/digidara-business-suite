-- CRM billing (approved launch pricing): plans, subscriptions, payment events,
-- and per-workspace plan state. Back up first. Idempotent (safe to re-run).
--
-- Existing workspaces become plan_code/subscription_status 'legacy' (unlimited)
-- so nobody is locked out; new signups start a 14-day trial in the app.
SET NAMES utf8mb4;

SET @has_plan = (SELECT COUNT(*) FROM information_schema.COLUMNS
                 WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'tenants' AND COLUMN_NAME = 'plan_code');
SET @statement = IF(@has_plan = 0,
    'ALTER TABLE tenants ADD COLUMN plan_code VARCHAR(40) NOT NULL DEFAULT ''legacy'' AFTER status, ADD COLUMN subscription_status VARCHAR(30) NOT NULL DEFAULT ''legacy'' AFTER plan_code, ADD COLUMN current_period_end DATETIME NULL AFTER subscription_status',
    'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

CREATE TABLE IF NOT EXISTS crm_plans (
    id               INT UNSIGNED NOT NULL AUTO_INCREMENT,
    code             VARCHAR(40) NOT NULL,
    name             VARCHAR(80) NOT NULL,
    price_paise      INT NOT NULL,
    razorpay_plan_id VARCHAR(64) NULL,
    is_active        TINYINT(1) NOT NULL DEFAULT 1,
    created_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_crm_plans_code (code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS crm_subscriptions (
    id                       INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id                INT UNSIGNED NOT NULL,
    plan_code                VARCHAR(40) NOT NULL,
    razorpay_subscription_id VARCHAR(64) NULL,
    razorpay_customer_id     VARCHAR(64) NULL,
    status                   VARCHAR(30) NOT NULL DEFAULT 'created',
    current_period_end       DATETIME NULL,
    created_at               DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at               DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_crm_subscriptions_rzp (razorpay_subscription_id),
    KEY idx_crm_subscriptions_tenant (tenant_id),
    CONSTRAINT fk_crm_subscriptions_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS crm_payment_events (
    id         INT UNSIGNED NOT NULL AUTO_INCREMENT,
    event_id   VARCHAR(80) NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_crm_payment_events (event_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT INTO crm_plans (code, name, price_paise) VALUES
    ('starter', 'Starter', 149900),
    ('pro', 'Pro', 399900),
    ('premium', 'Premium', 899900)
ON DUPLICATE KEY UPDATE
    razorpay_plan_id = IF(price_paise <> VALUES(price_paise), NULL, razorpay_plan_id),
    name = VALUES(name), price_paise = VALUES(price_paise), is_active = 1;
