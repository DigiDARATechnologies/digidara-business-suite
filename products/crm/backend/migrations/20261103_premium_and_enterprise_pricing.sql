-- Approved CRM pricing effective 03 Nov 2026.
-- Enterprise remains contact-led and is not an online-checkout plan.
-- Internal plan code `premium` is retained for compatibility.
SET NAMES utf8mb4;

-- Razorpay plan amounts are immutable. Clear provider IDs when the price or
-- display name changes so scripts/sync_razorpay_plans.py creates replacements.
INSERT INTO crm_plans (code, name, price_paise) VALUES
  ('starter', 'Basic', 79900),
  ('pro', 'Pro', 249900),
  ('premium', 'Premium', 499900)
ON DUPLICATE KEY UPDATE
  razorpay_plan_id = IF(
    price_paise <> VALUES(price_paise) OR name <> VALUES(name),
    NULL,
    razorpay_plan_id
  ),
  name = VALUES(name),
  price_paise = VALUES(price_paise),
  is_active = 1;
