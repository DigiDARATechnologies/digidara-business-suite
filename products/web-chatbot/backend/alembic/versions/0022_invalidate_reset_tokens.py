"""invalidate outstanding password reset tokens

Raw reset tokens were written to application logs together with the
requester's email whenever no mail provider was configured (see
routers/auth.py's forgot_password, fixed alongside this migration). Any
token issued before that logging was removed could already have leaked to
whoever could read the logs. Mark every currently-unused, unexpired token
as used so none of them can still be redeemed regardless of what leaked --
a user with a reset in flight just requests a new one.

Revision ID: 0022_invalidate_reset_tokens
Revises: 0021_messages_utf8mb4
Create Date: 2026-09-24
"""
from alembic import op

revision = "0022_invalidate_reset_tokens"
down_revision = "0021_messages_utf8mb4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("UPDATE password_reset_tokens SET used_at = NOW() WHERE used_at IS NULL")


def downgrade() -> None:
    # Not reversible -- we can't tell which rows this touched apart from
    # ones that were already legitimately used, and un-consuming a
    # legitimately-used token would be a correctness bug, not a fix.
    pass
