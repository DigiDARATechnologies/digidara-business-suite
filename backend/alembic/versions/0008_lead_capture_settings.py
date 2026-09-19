"""lead capture settings per agent

Revision ID: 0008_lead_capture_settings
Revises: 0007_agent_branding
Create Date: 2026-09-04

Adds per-agent lead-capture field configuration columns to the agents table.
Each column stores one of: 'required', 'optional', 'hidden'.
All default to 'required' so existing agents immediately gate visitors.

  lead_capture_name  -- controls the Name field
  lead_capture_email -- controls the Email field
  lead_capture_phone -- controls the Phone field
"""
from alembic import op
import sqlalchemy as sa

revision = "0008_lead_capture_settings"
down_revision = "0007_agent_branding"
branch_labels = None
depends_on = None

_VALID = sa.CheckConstraint(
    "lead_capture_name IN ('required','optional','hidden')"
    " AND lead_capture_email IN ('required','optional','hidden')"
    " AND lead_capture_phone IN ('required','optional','hidden')",
    name="ck_agents_lead_capture_modes",
)


def upgrade() -> None:
    op.add_column(
        "agents",
        sa.Column("lead_capture_name", sa.String(10), nullable=False, server_default="required"),
    )
    op.add_column(
        "agents",
        sa.Column("lead_capture_email", sa.String(10), nullable=False, server_default="required"),
    )
    op.add_column(
        "agents",
        sa.Column("lead_capture_phone", sa.String(10), nullable=False, server_default="required"),
    )


def downgrade() -> None:
    op.drop_column("agents", "lead_capture_phone")
    op.drop_column("agents", "lead_capture_email")
    op.drop_column("agents", "lead_capture_name")
