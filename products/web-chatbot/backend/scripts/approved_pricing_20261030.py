"""One-time approved catalogue migration. Run before deploying new models."""
import json
from sqlalchemy import inspect, text
from database import engine

OLD = {
    "starter": {"code":"starter","tokens":3000000,"social_channels":1,"documents":20},
    "pro": {"code":"pro","tokens":12000000,"social_channels":2,"documents":100},
    "premium": {"code":"premium","tokens":40000000,"social_channels":3,"documents":None},
}

def migrate():
    with engine.begin() as conn:
        cols = {c["name"] for c in inspect(conn).get_columns("tenants")}
        if "pricing_snapshot" not in cols:
            conn.execute(text("ALTER TABLE tenants ADD COLUMN pricing_snapshot JSON NULL"))
            rows = conn.execute(text("SELECT id,plan,current_period_end FROM tenants WHERE subscription_status='active' AND current_period_end>UTC_TIMESTAMP() AND plan IN ('starter','pro','premium')")).mappings()
            for row in rows:
                snapshot = {**OLD[row["plan"]], "paid_until": row["current_period_end"].isoformat()}
                conn.execute(text("UPDATE tenants SET pricing_snapshot=:snapshot WHERE id=:tid"), {"snapshot":json.dumps(snapshot),"tid":row["id"]})
        if "enabled_channels" not in cols:
            conn.execute(text("ALTER TABLE tenants ADD COLUMN enabled_channels JSON NULL"))
    print("Approved pricing schema and existing paid allowances preserved.")

if __name__ == "__main__":
    migrate()
