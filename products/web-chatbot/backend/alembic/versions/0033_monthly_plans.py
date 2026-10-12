"""Monthly plans: tenant subscription state + Razorpay plan ids

Revision ID: 0033_monthly_plans
Revises: 0032_human_reply
Create Date: 2026-10-13
"""
import sqlalchemy as sa
from alembic import op

revision = "0033_monthly_plans"
down_revision = "0032_human_reply"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("tenants", sa.Column("subscription_status", sa.String(30), nullable=False, server_default="none"))
    op.add_column("tenants", sa.Column("current_period_end", sa.DateTime(), nullable=True))
    op.add_column("tenants", sa.Column("razorpay_subscription_id", sa.String(64), nullable=True))
    op.create_table(
        "razorpay_plans",
        sa.Column("code", sa.String(50), primary_key=True),
        sa.Column("amount_paise", sa.Integer(), nullable=False),
        sa.Column("razorpay_plan_id", sa.String(64), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("razorpay_plans")
    op.drop_column("tenants", "razorpay_subscription_id")
    op.drop_column("tenants", "current_period_end")
    op.drop_column("tenants", "subscription_status")
