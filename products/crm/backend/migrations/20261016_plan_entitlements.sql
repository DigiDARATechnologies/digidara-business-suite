-- Final approved CRM plan entitlements and the verified DigiDARA exception.
-- Back up first. Safe to re-run.
SET NAMES utf8mb4;

SET @has_billing_exempt = (SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'tenants' AND COLUMN_NAME = 'billing_exempt');
SET @statement = IF(@has_billing_exempt = 0,
  'ALTER TABLE tenants ADD COLUMN billing_exempt TINYINT(1) NOT NULL DEFAULT 0 AFTER current_period_end',
  'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

SET @has_billing_exemption_reason = (SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'tenants' AND COLUMN_NAME = 'billing_exemption_reason');
SET @statement = IF(@has_billing_exemption_reason = 0,
  'ALTER TABLE tenants ADD COLUMN billing_exemption_reason VARCHAR(190) NULL AFTER billing_exempt',
  'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

-- Only the verified internal company account receives permanent free access.
UPDATE tenants t
JOIN users u ON u.tenant_id = t.id
SET t.billing_exempt = 1,
    t.billing_exemption_reason = 'Verified DigiDARA company workspace',
    t.plan_code = 'premium',
    t.subscription_status = 'exempt',
    t.current_period_end = NULL
WHERE LOWER(TRIM(u.email)) = 'digidaratechnologies@gmail.com'
  AND u.email_verified_at IS NOT NULL
  AND u.role = 'admin';

-- Give other pre-billing workspaces a single 3-day Pro transition trial.
UPDATE tenants
SET plan_code = 'pro',
    subscription_status = 'trialing',
    current_period_end = DATE_ADD(UTC_TIMESTAMP(), INTERVAL 3 DAY)
WHERE subscription_status = 'legacy' AND billing_exempt = 0;

-- Tenants created outside the normal signup flow also enter the Pro trial;
-- plan_service derives a 3-day end from created_at if no end was persisted.
ALTER TABLE tenants ALTER COLUMN plan_code SET DEFAULT 'pro';
ALTER TABLE tenants ALTER COLUMN subscription_status SET DEFAULT 'trialing';

INSERT INTO crm_plans (code, name, price_paise) VALUES
  ('starter', 'Basic', 99900),
  ('pro', 'Pro', 249900),
  ('premium', 'Premium', 599900)
ON DUPLICATE KEY UPDATE name = VALUES(name), price_paise = VALUES(price_paise), is_active = 1;
