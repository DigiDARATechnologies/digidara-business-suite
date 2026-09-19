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
    conn = op.get_bind()
    # MySQL DDL commits immediately, so a failed migration can leave columns
    # behind even though Alembic has not recorded the revision yet.
    inspector = sa.inspect(conn)
    agent_columns = {column["name"] for column in inspector.get_columns("agents")}
    lead_columns = {column["name"] for column in inspector.get_columns("leads")}
    if "lead_capture_fields" not in agent_columns:
        op.add_column("agents", sa.Column("lead_capture_fields", sa.JSON(), nullable=True))
    if "custom_fields" not in lead_columns:
        op.add_column("leads", sa.Column("custom_fields", sa.JSON(), nullable=True))

    legacy_columns = ["lead_capture_name", "lead_capture_email", "lead_capture_phone"]
    # A previous attempt may already have dropped some of the legacy columns.
    selections = [name if name in agent_columns else f"'required' AS {name}" for name in legacy_columns]
    rows = conn.execute(
        sa.text("SELECT id, " + ", ".join(selections) + " FROM agents WHERE lead_capture_fields IS NULL")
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

    checks = {check["name"] for check in sa.inspect(conn).get_check_constraints("agents")}
    if "ck_agents_lead_capture_modes" in checks:
        op.drop_constraint("ck_agents_lead_capture_modes", "agents", type_="check")
    for name in legacy_columns:
        if name in agent_columns:
            op.drop_column("agents", name)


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
