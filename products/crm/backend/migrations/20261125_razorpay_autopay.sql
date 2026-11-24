-- Razorpay monthly autopay subscriptions (catalogue v2).
-- Additive and safe to re-run: adds columns/tables only, drops nothing.
--
-- * Every subscription row that exists before autopay is marked is_legacy = 1.
--   New autopay rows always store razorpay_plan_id, so the backfill below never
--   touches them on a re-run. Legacy rows keep their own price and are never
--   patched, cancelled or repriced automatically by the application.
-- * tenants.trial_ends_at is backfilled for workspaces currently in trial.
--
-- Apply:  mysql digidara_crm12 < backend/migrations/20261125_razorpay_autopay.sql
SET NAMES utf8mb4;

SET @has_tenants_trial_ends_at = (SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'tenants' AND COLUMN_NAME = 'trial_ends_at');
SET @statement = IF(@has_tenants_trial_ends_at = 0, "ALTER TABLE tenants ADD COLUMN trial_ends_at DATETIME NULL", 'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

SET @has_tenants_billing_issue_since = (SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'tenants' AND COLUMN_NAME = 'billing_issue_since');
SET @statement = IF(@has_tenants_billing_issue_since = 0, "ALTER TABLE tenants ADD COLUMN billing_issue_since DATETIME NULL", 'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

SET @has_tenants_billing_gstin = (SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'tenants' AND COLUMN_NAME = 'billing_gstin');
SET @statement = IF(@has_tenants_billing_gstin = 0, "ALTER TABLE tenants ADD COLUMN billing_gstin VARCHAR(15) NULL", 'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

SET @has_tenants_billing_legal_name = (SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'tenants' AND COLUMN_NAME = 'billing_legal_name');
SET @statement = IF(@has_tenants_billing_legal_name = 0, "ALTER TABLE tenants ADD COLUMN billing_legal_name VARCHAR(190) NULL", 'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

SET @has_tenants_billing_state = (SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'tenants' AND COLUMN_NAME = 'billing_state');
SET @statement = IF(@has_tenants_billing_state = 0, "ALTER TABLE tenants ADD COLUMN billing_state VARCHAR(60) NULL", 'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

SET @has_crm_subscriptions_razorpay_plan_id = (SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'crm_subscriptions' AND COLUMN_NAME = 'razorpay_plan_id');
SET @statement = IF(@has_crm_subscriptions_razorpay_plan_id = 0, "ALTER TABLE crm_subscriptions ADD COLUMN razorpay_plan_id VARCHAR(64) NULL", 'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

SET @has_crm_subscriptions_cycle = (SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'crm_subscriptions' AND COLUMN_NAME = 'cycle');
SET @statement = IF(@has_crm_subscriptions_cycle = 0, "ALTER TABLE crm_subscriptions ADD COLUMN cycle VARCHAR(20) NOT NULL DEFAULT 'monthly'", 'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

SET @has_crm_subscriptions_payment_method = (SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'crm_subscriptions' AND COLUMN_NAME = 'payment_method');
SET @statement = IF(@has_crm_subscriptions_payment_method = 0, "ALTER TABLE crm_subscriptions ADD COLUMN payment_method VARCHAR(20) NULL", 'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

SET @has_crm_subscriptions_amount_paise = (SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'crm_subscriptions' AND COLUMN_NAME = 'amount_paise');
SET @statement = IF(@has_crm_subscriptions_amount_paise = 0, "ALTER TABLE crm_subscriptions ADD COLUMN amount_paise INT NULL", 'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

SET @has_crm_subscriptions_current_start = (SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'crm_subscriptions' AND COLUMN_NAME = 'current_start');
SET @statement = IF(@has_crm_subscriptions_current_start = 0, "ALTER TABLE crm_subscriptions ADD COLUMN current_start DATETIME NULL", 'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

SET @has_crm_subscriptions_start_at = (SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'crm_subscriptions' AND COLUMN_NAME = 'start_at');
SET @statement = IF(@has_crm_subscriptions_start_at = 0, "ALTER TABLE crm_subscriptions ADD COLUMN start_at DATETIME NULL", 'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

SET @has_crm_subscriptions_cancel_at_cycle_end = (SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'crm_subscriptions' AND COLUMN_NAME = 'cancel_at_cycle_end');
SET @statement = IF(@has_crm_subscriptions_cancel_at_cycle_end = 0, "ALTER TABLE crm_subscriptions ADD COLUMN cancel_at_cycle_end TINYINT(1) NOT NULL DEFAULT 0", 'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

SET @has_crm_subscriptions_replaces_subscription_id = (SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'crm_subscriptions' AND COLUMN_NAME = 'replaces_subscription_id');
SET @statement = IF(@has_crm_subscriptions_replaces_subscription_id = 0, "ALTER TABLE crm_subscriptions ADD COLUMN replaces_subscription_id VARCHAR(64) NULL", 'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

SET @has_crm_subscriptions_pending_since = (SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'crm_subscriptions' AND COLUMN_NAME = 'pending_since');
SET @statement = IF(@has_crm_subscriptions_pending_since = 0, "ALTER TABLE crm_subscriptions ADD COLUMN pending_since DATETIME NULL", 'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

SET @has_crm_subscriptions_is_legacy = (SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'crm_subscriptions' AND COLUMN_NAME = 'is_legacy');
SET @statement = IF(@has_crm_subscriptions_is_legacy = 0, "ALTER TABLE crm_subscriptions ADD COLUMN is_legacy TINYINT(1) NOT NULL DEFAULT 0", 'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

SET @has_crm_subscriptions_scheduled_plan_code = (SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'crm_subscriptions' AND COLUMN_NAME = 'scheduled_plan_code');
SET @statement = IF(@has_crm_subscriptions_scheduled_plan_code = 0, "ALTER TABLE crm_subscriptions ADD COLUMN scheduled_plan_code VARCHAR(40) NULL", 'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

SET @has_crm_subscriptions_scheduled_change_at = (SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'crm_subscriptions' AND COLUMN_NAME = 'scheduled_change_at');
SET @statement = IF(@has_crm_subscriptions_scheduled_change_at = 0, "ALTER TABLE crm_subscriptions ADD COLUMN scheduled_change_at DATETIME NULL", 'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

SET @has_crm_subscriptions_last_payment_error = (SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'crm_subscriptions' AND COLUMN_NAME = 'last_payment_error');
SET @statement = IF(@has_crm_subscriptions_last_payment_error = 0, "ALTER TABLE crm_subscriptions ADD COLUMN last_payment_error VARCHAR(255) NULL", 'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

SET @has_crm_subscriptions_last_payment_failed_at = (SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'crm_subscriptions' AND COLUMN_NAME = 'last_payment_failed_at');
SET @statement = IF(@has_crm_subscriptions_last_payment_failed_at = 0, "ALTER TABLE crm_subscriptions ADD COLUMN last_payment_failed_at DATETIME NULL", 'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

SET @has_crm_payment_events_payload = (SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'crm_payment_events' AND COLUMN_NAME = 'payload');
SET @statement = IF(@has_crm_payment_events_payload = 0, "ALTER TABLE crm_payment_events ADD COLUMN payload LONGTEXT NULL", 'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

SET @has_crm_payment_events_processed_at = (SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'crm_payment_events' AND COLUMN_NAME = 'processed_at');
SET @statement = IF(@has_crm_payment_events_processed_at = 0, "ALTER TABLE crm_payment_events ADD COLUMN processed_at DATETIME NULL", 'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

SET @has_crm_payment_events_error = (SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'crm_payment_events' AND COLUMN_NAME = 'error');
SET @statement = IF(@has_crm_payment_events_error = 0, "ALTER TABLE crm_payment_events ADD COLUMN error VARCHAR(255) NULL", 'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

SET @has_sub_status_index = (SELECT COUNT(*) FROM information_schema.STATISTICS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'crm_subscriptions' AND INDEX_NAME = 'idx_crm_subscriptions_tenant_status');
SET @statement = IF(@has_sub_status_index = 0,
  'CREATE INDEX idx_crm_subscriptions_tenant_status ON crm_subscriptions (tenant_id, status)', 'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

CREATE TABLE IF NOT EXISTS crm_billing_payments (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  tenant_id INT UNSIGNED NOT NULL,
  razorpay_subscription_id VARCHAR(64) NULL,
  razorpay_payment_id VARCHAR(80) NOT NULL,
  razorpay_invoice_id VARCHAR(80) NULL,
  amount_paise INT NOT NULL,
  plan_code VARCHAR(40) NULL,
  period_start DATETIME NULL,
  period_end DATETIME NULL,
  invoice_url VARCHAR(500) NULL,
  paid_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_crm_billing_payments_payment (razorpay_payment_id),
  KEY idx_crm_billing_payments_tenant (tenant_id, paid_at),
  KEY idx_crm_billing_payments_invoice (razorpay_invoice_id),
  CONSTRAINT fk_crm_billing_payments_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Backfill: pre-autopay rows are legacy (new rows always carry a plan ID).
UPDATE crm_subscriptions SET is_legacy = 1
WHERE razorpay_plan_id IS NULL AND is_legacy = 0;

UPDATE tenants SET trial_ends_at = current_period_end
WHERE subscription_status = 'trialing' AND trial_ends_at IS NULL AND current_period_end IS NOT NULL;

-- Review after applying: the legacy autopay subscriptions and their workspaces.
SELECT s.id, s.tenant_id, t.name AS workspace, t.entitlement_version, t.plan_code AS workspace_plan,
       s.plan_code, s.razorpay_subscription_id, s.status, s.current_period_end, s.is_legacy
FROM crm_subscriptions s LEFT JOIN tenants t ON t.id = s.tenant_id
WHERE s.razorpay_subscription_id IS NOT NULL
ORDER BY s.id;
