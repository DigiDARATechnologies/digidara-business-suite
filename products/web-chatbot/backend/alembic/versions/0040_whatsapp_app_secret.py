"""WhatsApp connections can carry the customer's own Meta app secret (bring-your-own-app webhooks)."""
import sqlalchemy as sa
from alembic import op

revision = "0040_whatsapp_app_secret"
down_revision = "0039_token_plans"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("whatsapp_connections", sa.Column("app_secret", sa.Text(), nullable=True))


def downgrade():
    op.drop_column("whatsapp_connections", "app_secret")
