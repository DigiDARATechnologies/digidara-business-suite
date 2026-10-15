-- Revised launch pricing (Oct 2026). Run manually after backup.
-- A changed price clears razorpay_plan_id so scripts/sync_razorpay_plans.py
-- creates new Razorpay plans (Razorpay plan amounts cannot be edited).
INSERT INTO crm_plans (code, name, price_paise) VALUES
    ('starter', 'Starter', 99900),
    ('pro', 'Pro', 249900),
    ('premium', 'Premium', 599900)
ON DUPLICATE KEY UPDATE
    razorpay_plan_id = IF(price_paise <> VALUES(price_paise), NULL, razorpay_plan_id),
    name = VALUES(name), price_paise = VALUES(price_paise), is_active = 1;
