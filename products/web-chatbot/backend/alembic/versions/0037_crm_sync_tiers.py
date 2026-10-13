"""Persist manual CRM lead group selections."""
from alembic import op
import sqlalchemy as sa
revision = "0037_crm_sync_tiers"
down_revision = "0036_crm_sync_channels"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("crm_sync_jobs",sa.Column("tiers_json",sa.Text(),nullable=True))


def downgrade():
    raise RuntimeError("Keep the additive schema on code rollback to preserve sync selections")
