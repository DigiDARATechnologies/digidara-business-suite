-- Per-license CRM pricing approved 27 Oct 2026.
-- Safe to re-run. Internal plan code `premium` is retained for compatibility;
-- its customer-facing name is now Platinum.
SET NAMES utf8mb4;

-- Razorpay plan amounts are immutable. Clear IDs when a name or amount changes
-- so scripts/sync_razorpay_plans.py creates matching replacement plans.
INSERT INTO crm_plans (code, name, price_paise) VALUES
  ('starter', 'Basic', 79900),
  ('pro', 'Pro', 159900),
  ('premium', 'Platinum', 279900)
ON DUPLICATE KEY UPDATE
  razorpay_plan_id = IF(
    price_paise <> VALUES(price_paise) OR name <> VALUES(name),
    NULL,
    razorpay_plan_id
  ),
  name = VALUES(name),
  price_paise = VALUES(price_paise),
  is_active = 1;

