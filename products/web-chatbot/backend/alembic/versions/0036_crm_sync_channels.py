"""Channel-scoped manual CRM sync jobs."""
from alembic import op
import sqlalchemy as sa
revision = "0036_crm_sync_channels"
down_revision = "0035_crm_sync_jobs"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("crm_sync_jobs") as batch:
        batch.alter_column("active_tenant", existing_type=sa.String(36), type_=sa.String(64), existing_nullable=True)
        batch.add_column(sa.Column("channel",sa.String(20),nullable=True))


def downgrade():
    raise RuntimeError("Manual rollback required: preserve channel job history")
