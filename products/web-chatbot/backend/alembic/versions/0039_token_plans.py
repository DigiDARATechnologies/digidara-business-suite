"""Automation is billed in tokens again (final pricing): pack replies -> tokens."""
from alembic import op

revision = "0039_token_plans"
down_revision = "0038_reply_plans"
branch_labels = None
depends_on = None

TOKENS_PER_REPLY = 2200


def upgrade():
    op.execute(f"UPDATE tenants SET token_balance = token_balance * {TOKENS_PER_REPLY} WHERE token_balance > 0")


def downgrade():
    raise RuntimeError("Restore from backup instead")
