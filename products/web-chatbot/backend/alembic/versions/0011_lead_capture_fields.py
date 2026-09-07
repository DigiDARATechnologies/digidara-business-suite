"""replace fixed lead-capture columns with a configurable field list

Revision ID: 0011_lead_capture_fields
Revises: 0010_quick_questions
Create Date: 2026-09-07

Replaces the fixed lead_capture_name/email/phone columns on agents with a
single `lead_capture_fields` JSON column holding an arbitrary list of
{key, label, type, mode} objects — lets the business owner define any custom
pre-chat fields, not just Name/Email/Phone. Existing values are migrated
into the new shape before the old columns are dropped.

Also adds `custom_fields` (JSON) to leads, so submitted answers for any
field set can be stored as flexible key/value data alongside the existing
fixed name/email/phone columns.
"""
import json

from alembic import op
import sqlalchemy as sa

revision = "0011_lead_capture_fields"
down_revision = "0010_quick_questions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("agents", sa.Column("lead_capture_fields", sa.JSON(), nullable=True))
    op.add_column("leads", sa.Column("custom_fields", sa.JSON(), nullable=True))

    conn = op.get_bind()
    rows = conn.execute(
        sa.text("SELECT id, lead_capture_name, lead_capture_email, lead_capture_phone FROM agents")
    ).fetchall()
    for row in rows:
        fields = [
            {"key": "name", "label": "Name", "type": "text", "mode": row.lead_capture_name},
            {"key": "email", "label": "Email", "type": "email", "mode": row.lead_capture_email},
            {"key": "phone", "label": "Phone", "type": "phone", "mode": row.lead_capture_phone},
        ]
        conn.execute(
            sa.text("UPDATE agents SET lead_capture_fields = :fields WHERE id = :id"),
            {"fields": json.dumps(fields), "id": row.id},
        )

    op.drop_constraint("ck_agents_lead_capture_modes", "agents", type_="check")
    op.drop_column("agents", "lead_capture_name")
    op.drop_column("agents", "lead_capture_email")
    op.drop_column("agents", "lead_capture_phone")


def downgrade() -> None:
    op.add_column(
        "agents", sa.Column("lead_capture_name", sa.String(10), nullable=False, server_default="required")
    )
    op.add_column(
        "agents", sa.Column("lead_capture_email", sa.String(10), nullable=False, server_default="required")
    )
    op.add_column(
        "agents", sa.Column("lead_capture_phone", sa.String(10), nullable=False, server_default="required")
    )
    op.create_check_constraint(
        "ck_agents_lead_capture_modes",
        "agents",
        "lead_capture_name IN ('required','optional','hidden')"
        " AND lead_capture_email IN ('required','optional','hidden')"
        " AND lead_capture_phone IN ('required','optional','hidden')",
    )
    op.drop_column("agents", "lead_capture_fields")
    op.drop_column("leads", "custom_fields")
