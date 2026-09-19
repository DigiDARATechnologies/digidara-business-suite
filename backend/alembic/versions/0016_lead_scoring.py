"""add lead_score/lead_score_reason for hot/warm/cold classification

Revision ID: 0016_lead_scoring
Revises: 0015_instagram_drop_page_id
Create Date: 2026-09-12
"""
from alembic import op
import sqlalchemy as sa

revision = "0016_lead_scoring"
down_revision = "0015_instagram_drop_page_id"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("leads", sa.Column("lead_score", sa.String(10), nullable=True))
    op.add_column("leads", sa.Column("lead_score_reason", sa.Text(), nullable=True))
    op.create_check_constraint(
        "ck_leads_score", "leads", "lead_score IS NULL OR lead_score IN ('Hot', 'Warm', 'Cold')"
    )


def downgrade() -> None:
    op.drop_constraint("ck_leads_score", "leads", type_="check")
    op.drop_column("leads", "lead_score_reason")
    op.drop_column("leads", "lead_score")
