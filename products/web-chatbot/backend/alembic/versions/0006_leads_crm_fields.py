"""leads: add crm_synced_at and crm_external_id

Revision ID: 0006_leads_crm_fields
Revises: 0005_token_usage
Create Date: 2026-09-04

These two columns are kept NULL until a CRM integration is wired up.
Adding them now avoids a schema migration at integration time.

  crm_synced_at    -- UTC timestamp of the last successful push to the
                      external CRM; NULL means never synced.
  crm_external_id  -- ID assigned by the external CRM system (e.g. a
                      HubSpot contact ID or Salesforce lead ID).
                      Indexed so we can quickly look up a lead by its
                      CRM counterpart without a full-table scan.
"""
from alembic import op
import sqlalchemy as sa

revision = "0006_leads_crm_fields"
down_revision = "0005_token_usage"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("leads", sa.Column("crm_synced_at", sa.DateTime(), nullable=True))
    op.add_column("leads", sa.Column("crm_external_id", sa.String(255), nullable=True))
    op.create_index("ix_leads_crm_external_id", "leads", ["crm_external_id"])


def downgrade() -> None:
    op.drop_index("ix_leads_crm_external_id", table_name="leads")
    op.drop_column("leads", "crm_external_id")
    op.drop_column("leads", "crm_synced_at")