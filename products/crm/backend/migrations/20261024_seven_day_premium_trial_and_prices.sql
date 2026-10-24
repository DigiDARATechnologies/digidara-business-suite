-- Seven-day Premium trial and revised monthly CRM prices (24 Oct 2026).
-- Safe to re-run. Existing trial end dates and paid subscriptions are preserved.
SET NAMES utf8mb4;

ALTER TABLE tenants ALTER COLUMN plan_code SET DEFAULT 'premium';

-- Razorpay plan amounts are immutable. Clear only IDs whose price changed so
-- scripts/sync_razorpay_plans.py can create replacement provider plans.
INSERT INTO crm_plans (code, name, price_paise) VALUES
  ('starter', 'Basic', 69900),
  ('pro', 'Pro', 149900),
  ('premium', 'Premium', 249900)
ON DUPLICATE KEY UPDATE
  razorpay_plan_id = IF(price_paise <> VALUES(price_paise), NULL, razorpay_plan_id),
  name = VALUES(name), price_paise = VALUES(price_paise), is_active = 1;

-- Trial length and Premium entitlements are applied by plan_service.start_trial
-- to new email and Google signups. We intentionally do not rewrite existing
-- tenants' paid plans or extend previously issued trial end dates here.
