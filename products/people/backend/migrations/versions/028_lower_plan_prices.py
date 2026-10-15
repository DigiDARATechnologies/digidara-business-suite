"""Revised launch pricing (Oct 2026): Starter 499, Pro 1,499, Premium 3,499.

A changed price clears razorpay_plan_id so a new Razorpay plan is created
(Razorpay plan amounts cannot be edited).
"""


def upgrade(conn):
    cursor = conn.cursor()
    try:
        for code, price in (("starter", 49900), ("pro", 149900), ("premium", 349900)):
            cursor.execute(
                "INSERT INTO billing_plans (code, price_paise) VALUES (%s,%s) "
                "ON DUPLICATE KEY UPDATE razorpay_plan_id=IF(price_paise<>VALUES(price_paise),NULL,razorpay_plan_id), "
                "price_paise=VALUES(price_paise)",
                (code, price),
            )
        conn.commit()
    finally:
        cursor.close()
