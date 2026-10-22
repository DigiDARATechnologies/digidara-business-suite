"""Leads remember when the team WhatsApp alert went out, so each lead alerts once."""
import sqlalchemy as sa
from alembic import op

revision = "0041_lead_team_alert"
down_revision = "0040_whatsapp_app_secret"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("leads", sa.Column("team_alert_sent_at", sa.DateTime(), nullable=True))


def downgrade():
    op.drop_column("leads", "team_alert_sent_at")
