"""Leads remember when the team "conversation summary" WhatsApp alert went out, so it is sent once."""
import sqlalchemy as sa
from alembic import op

revision = "0042_lead_team_summary"
down_revision = "0041_lead_team_alert"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("leads", sa.Column("team_summary_sent_at", sa.DateTime(), nullable=True))


def downgrade():
    op.drop_column("leads", "team_summary_sent_at")
