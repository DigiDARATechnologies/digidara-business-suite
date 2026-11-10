"""Independent external lead webhook configuration and delivery queue."""
from alembic import op

revision = "0045_lead_webhook"
down_revision = "0044_message_media"
branch_labels = None
depends_on = None


def upgrade():
    from lead_webhook_service import WebhookSetting, WebhookDelivery
    WebhookSetting.__table__.create(op.get_bind(), checkfirst=True)
    WebhookDelivery.__table__.create(op.get_bind(), checkfirst=True)


def downgrade():
    op.drop_table("lead_webhook_deliveries")
    op.drop_table("lead_webhook_settings")
