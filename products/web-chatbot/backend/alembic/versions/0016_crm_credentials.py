"""add crm_credentials table

Revision ID: 0016_crm_credentials
Revises: 0015_crm_outbox
Create Date: 2026-09-16
"""
from alembic import op
import sqlalchemy as sa

revision = "0016_crm_credentials"
down_revision = "0015_crm_outbox"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "crm_credentials",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("credential_ciphertext", sa.Text(), nullable=False),
        sa.Column("last_four", sa.String(8), nullable=True),
        sa.Column("rotated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    # Unique (not just indexed) -- enforces one credential row per tenant at
    # the database level, matching CrmCredential's SQLAlchemy definition.
    op.create_index("ix_crm_credentials_tenant_id", "crm_credentials", ["tenant_id"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_crm_credentials_tenant_id", table_name="crm_credentials")
    op.drop_table("crm_credentials")
