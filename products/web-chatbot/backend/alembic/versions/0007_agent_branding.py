"""agent branding fields

Revision ID: 0007_agent_branding
Revises: 0006_leads_crm_fields
Create Date: 2026-09-04

Adds customization columns to the agents table:
  welcome_message  -- Text, shown when the widget first opens
  brand_color      -- String(7), hex color code (e.g. #4f46e5)
  avatar_preset    -- String(50), preset icon name (e.g. chat, star, zap)
  avatar_url       -- Text, base64 data-URI for custom uploaded avatar image
"""
from alembic import op
import sqlalchemy as sa

revision = "0007_agent_branding"
down_revision = "0006_leads_crm_fields"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("agents", sa.Column("welcome_message", sa.Text(), nullable=True))
    op.add_column("agents", sa.Column("brand_color", sa.String(7), nullable=True))
    op.add_column("agents", sa.Column("avatar_preset", sa.String(50), nullable=True))
    op.add_column("agents", sa.Column("avatar_url", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("agents", "avatar_url")
    op.drop_column("agents", "avatar_preset")
    op.drop_column("agents", "brand_color")
    op.drop_column("agents", "welcome_message")