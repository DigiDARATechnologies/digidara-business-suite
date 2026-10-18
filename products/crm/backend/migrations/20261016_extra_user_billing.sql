-- Recurring extra-user quantities for CRM subscriptions. Safe to re-run.
SET NAMES utf8mb4;

SET @has_tenant_extra_users = (SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'tenants' AND COLUMN_NAME = 'extra_user_count');
SET @statement = IF(@has_tenant_extra_users = 0,
  'ALTER TABLE tenants ADD COLUMN extra_user_count INT NOT NULL DEFAULT 0 AFTER current_period_end', 'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

SET @has_subscription_extra_users = (SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'crm_subscriptions' AND COLUMN_NAME = 'extra_user_count');
SET @statement = IF(@has_subscription_extra_users = 0,
  'ALTER TABLE crm_subscriptions ADD COLUMN extra_user_count INT NOT NULL DEFAULT 0 AFTER current_period_end', 'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

CREATE TABLE IF NOT EXISTS crm_plan_variants (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  plan_code VARCHAR(40) NOT NULL,
  extra_user_count INT NOT NULL,
  price_paise INT NOT NULL,
  razorpay_plan_id VARCHAR(64) NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_crm_plan_variant (plan_code, extra_user_count, price_paise),
  UNIQUE KEY uq_crm_plan_variant_rzp (razorpay_plan_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
