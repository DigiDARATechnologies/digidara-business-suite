-- Razorpay subscription billing: plans/subscriptions/webhook-event ledger,
-- plus denormalized subscription fields on organizations so the per-call
-- entitlement check (app/services/telephony_service.start_outbound_call)
-- never needs an extra join on its hot path.
CREATE TABLE IF NOT EXISTS plans (
    id INT AUTO_INCREMENT PRIMARY KEY,
    code VARCHAR(50) NOT NULL UNIQUE,
    name VARCHAR(100) NOT NULL,
    price_inr_paise INT NOT NULL,
    monthly_call_limit INT NOT NULL,
    seat_limit INT NOT NULL DEFAULT 1,
    razorpay_plan_id VARCHAR(64) NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

-- Placeholder pricing only -- must be reviewed and replaced with real
-- tiers/prices before any live payment is taken.
INSERT INTO plans (code,name,price_inr_paise,monthly_call_limit,seat_limit) VALUES
    ('starter','Starter',999900,500,2),
    ('growth','Growth',2999900,2000,5),
    ('scale','Scale',7999900,10000,20)
ON DUPLICATE KEY UPDATE name=VALUES(name);

CREATE TABLE IF NOT EXISTS subscriptions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    organization_id INT NOT NULL,
    plan_code VARCHAR(50) NOT NULL,
    razorpay_subscription_id VARCHAR(64) NULL UNIQUE,
    razorpay_customer_id VARCHAR(64) NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'created',
    current_period_start DATETIME NULL,
    current_period_end DATETIME NULL,
    cancel_at_period_end BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_subscriptions_org (organization_id)
);

CREATE TABLE IF NOT EXISTS payment_webhook_events (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    razorpay_event_id VARCHAR(64) NOT NULL UNIQUE,
    event_type VARCHAR(100) NOT NULL,
    payload_json LONGTEXT NULL,
    processed_at TIMESTAMP NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

ALTER TABLE organizations ADD COLUMN IF NOT EXISTS razorpay_customer_id VARCHAR(64) NULL;
ALTER TABLE organizations ADD COLUMN IF NOT EXISTS subscription_status VARCHAR(30) NOT NULL DEFAULT 'trialing';
ALTER TABLE organizations ADD COLUMN IF NOT EXISTS current_period_start DATETIME NULL;
ALTER TABLE organizations ADD COLUMN IF NOT EXISTS current_period_end DATETIME NULL;
