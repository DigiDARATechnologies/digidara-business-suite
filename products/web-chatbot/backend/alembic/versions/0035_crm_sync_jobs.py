"""Tracked manual CRM sync jobs."""
from alembic import op
import sqlalchemy as sa
revision = "0035_crm_sync_jobs"
down_revision = "0034_crm_delivery_claims"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("crm_sync_jobs",
        sa.Column("id",sa.String(36),primary_key=True),
        sa.Column("tenant_id",sa.String(36),sa.ForeignKey("tenants.id"),nullable=False),
        sa.Column("active_tenant",sa.String(36),nullable=True,unique=True),
        sa.Column("status",sa.String(20),nullable=False),
        sa.Column("result_json",sa.Text(),nullable=False),
        sa.Column("error",sa.Text(),nullable=True))
    op.create_index("ix_crm_sync_jobs_tenant_id","crm_sync_jobs",["tenant_id"])

def downgrade():
    op.drop_table("crm_sync_jobs")
