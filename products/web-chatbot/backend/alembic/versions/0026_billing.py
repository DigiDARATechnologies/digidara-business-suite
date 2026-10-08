"""Prepaid token billing: tenant balance + Razorpay purchase ledger

Revision ID: 0026_billing
Revises: 0025_google_sign_in
Create Date: 2026-10-07
"""
import sqlalchemy as sa
from alembic import op

revision = "0026_billing"
down_revision = "0025_google_sign_in"
branch_labels = None
depends_on = None

# Must match billing_plans.TRIAL_TOKENS: existing tenants get the trial grant.
TRIAL_TOKENS = 100000


def upgrade() -> None:
    op.add_column(
        "tenants",
        sa.Column("token_balance", sa.BigInteger(), nullable=False, server_default=str(TRIAL_TOKENS)),
    )
    op.create_table(
        "billing_transactions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("pack_id", sa.String(50), nullable=False),
        sa.Column("tokens", sa.BigInteger(), nullable=False),
        sa.Column("amount_paise", sa.Integer(), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False, server_default="INR"),
        sa.Column("status", sa.String(20), nullable=False, server_default="created"),
        sa.Column("razorpay_order_id", sa.String(64), nullable=False, unique=True),
        sa.Column("razorpay_payment_id", sa.String(64), nullable=True, unique=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("paid_at", sa.DateTime(), nullable=True),
        sa.CheckConstraint("status IN ('created', 'paid', 'failed')", name="ck_billing_tx_status"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )
    op.create_index("ix_billing_transactions_tenant_id", "billing_transactions", ["tenant_id"])


def downgrade() -> None:
    op.drop_table("billing_transactions")
    op.drop_column("tenants", "token_balance")
