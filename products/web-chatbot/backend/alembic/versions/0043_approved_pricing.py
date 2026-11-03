"""Preserve existing paid limits until renewal; selectable platforms."""
from alembic import op
import sqlalchemy as sa
import json
revision = "0043_approved_pricing"
down_revision = "0042_lead_team_summary"
branch_labels = None
depends_on = None

def upgrade():
    conn = op.get_bind()
    cols = {c["name"] for c in sa.inspect(conn).get_columns("tenants")}
    if "pricing_snapshot" not in cols:
        op.add_column("tenants", sa.Column("pricing_snapshot", sa.JSON(), nullable=True))
        from scripts.approved_pricing_20261030 import OLD
        for row in conn.execute(sa.text("SELECT id,plan,current_period_end FROM tenants WHERE subscription_status='active' AND current_period_end>UTC_TIMESTAMP() AND plan IN ('starter','pro','premium')")).mappings():
            conn.execute(sa.text("UPDATE tenants SET pricing_snapshot=:value WHERE id=:tid"), {"tid":row["id"], "value":json.dumps({**OLD[row["plan"]],"paid_until":row["current_period_end"].isoformat()})})
    if "enabled_channels" not in cols:
        op.add_column("tenants", sa.Column("enabled_channels", sa.JSON(), nullable=True))

def downgrade():
    raise RuntimeError("Restore the entitlement backup instead of dropping paid snapshots.")
