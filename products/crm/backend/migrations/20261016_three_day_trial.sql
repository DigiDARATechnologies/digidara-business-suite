-- Shorten previously issued 14-day CRM trials to the approved 3-day period.
-- Safe to re-run: only trial ends more than three days away are changed.
SET NAMES utf8mb4;

UPDATE tenants
SET current_period_end = DATE_SUB(current_period_end, INTERVAL 11 DAY)
WHERE subscription_status = 'trialing'
  AND current_period_end IS NOT NULL
  AND current_period_end > DATE_ADD(UTC_TIMESTAMP(), INTERVAL 3 DAY);

ALTER TABLE tenants ALTER COLUMN plan_code SET DEFAULT 'pro';
ALTER TABLE tenants ALTER COLUMN subscription_status SET DEFAULT 'trialing';
