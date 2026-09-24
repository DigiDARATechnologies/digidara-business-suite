"""add users.password_changed_at for session revocation on password reset

Revision ID: 0023_password_changed_at
Revises: 0022_invalidate_reset_tokens
Create Date: 2026-09-24
"""
from alembic import op
import sqlalchemy as sa

revision = "0023_password_changed_at"
down_revision = "0022_invalidate_reset_tokens"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("password_changed_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "password_changed_at")
