"""Sell Automation in AI replies: trial end, extra channel slots, reply flag.

Old token balances become pack replies at TOKENS_PER_REPLY tokens per reply.
"""
from alembic import op
import sqlalchemy as sa

revision = "0038_reply_plans"
down_revision = "0037_crm_sync_tiers"
branch_labels = None
depends_on = None

TOKENS_PER_REPLY = 2200


def upgrade():
    op.add_column("tenants", sa.Column("trial_ends_at", sa.DateTime(), nullable=True))
    op.add_column("tenants", sa.Column("extra_channel_slots", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("token_usages", sa.Column("is_reply", sa.Boolean(), nullable=False, server_default=sa.true()))
    op.execute(
        f"UPDATE tenants SET token_balance = CASE WHEN token_balance > 0 "
        f"THEN CEIL(token_balance / {TOKENS_PER_REPLY}) ELSE 0 END"
    )
    op.alter_column("tenants", "token_balance", existing_type=sa.BigInteger(), server_default="0", existing_nullable=False)


def downgrade():
    raise RuntimeError("Reply balances cannot be converted back to tokens; restore from backup instead")
