"""Billing (approved launch pricing): per-tenant plan state and Razorpay records.

Existing tenants become 'legacy' (unlimited) so nobody is locked out; new
tenants start a 14-day trial in the application (services/plan_service.py).
"""


def _column(cursor, table, column):
    cursor.execute(
        "SELECT 1 FROM information_schema.COLUMNS "
        "WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND COLUMN_NAME=%s",
        (table, column),
    )
    return bool(cursor.fetchone())


def upgrade(conn):
    cursor = conn.cursor()
    try:
        if not _column(cursor, "tenants", "plan_code"):
            cursor.execute(
                "ALTER TABLE tenants "
                "ADD COLUMN plan_code VARCHAR(40) NOT NULL DEFAULT 'legacy', "
                "ADD COLUMN subscription_status VARCHAR(30) NOT NULL DEFAULT 'legacy', "
                "ADD COLUMN current_period_end DATETIME NULL"
            )
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS billing_plans (
                code VARCHAR(40) PRIMARY KEY,
                price_paise INT NOT NULL,
                razorpay_plan_id VARCHAR(64) NULL
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS billing_subscriptions (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                tenant_id BIGINT NOT NULL,
                plan_code VARCHAR(40) NOT NULL,
                razorpay_subscription_id VARCHAR(64) NULL UNIQUE,
                status VARCHAR(30) NOT NULL DEFAULT 'created',
                current_period_end DATETIME NULL,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                INDEX idx_billing_subscriptions_tenant (tenant_id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS billing_payment_events (
                event_id VARCHAR(80) PRIMARY KEY,
                event_type VARCHAR(80) NOT NULL,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        for code, price in (("starter", 99900), ("pro", 249900), ("premium", 599900)):
            cursor.execute(
                "INSERT INTO billing_plans (code, price_paise) VALUES (%s,%s) "
                "ON DUPLICATE KEY UPDATE razorpay_plan_id=IF(price_paise<>VALUES(price_paise),NULL,razorpay_plan_id), "
                "price_paise=VALUES(price_paise)",
                (code, price),
            )
        conn.commit()
    finally:
        cursor.close()
