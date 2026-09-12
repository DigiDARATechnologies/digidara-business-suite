ALTER TABLE organizations DROP COLUMN IF EXISTS current_period_end;
ALTER TABLE organizations DROP COLUMN IF EXISTS subscription_status;
ALTER TABLE organizations DROP COLUMN IF EXISTS razorpay_customer_id;

DROP TABLE IF EXISTS payment_webhook_events;
DROP TABLE IF EXISTS subscriptions;
DROP TABLE IF EXISTS plans;
