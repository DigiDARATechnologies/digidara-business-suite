"""drop page_id from instagram_connections (direct Instagram Login flow)

Revision ID: 0015_instagram_drop_page_id
Revises: 0014_instagram_connections
Create Date: 2026-09-12
"""
from alembic import op
import sqlalchemy as sa

revision = "0015_instagram_drop_page_id"
down_revision = "0014_instagram_connections"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_column("instagram_connections", "page_id")


def downgrade() -> None:
    op.add_column("instagram_connections", sa.Column("page_id", sa.String(64), nullable=True))
