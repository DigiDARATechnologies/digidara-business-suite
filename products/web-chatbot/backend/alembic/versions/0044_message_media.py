"""Keep the photos and stickers customers send, so the Conversations page can show them."""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision = "0044_message_media"
down_revision = "0043_approved_pricing"
branch_labels = None
depends_on = None


def upgrade():
    if sa.inspect(op.get_bind()).has_table("message_media"):
        return
    op.create_table(
        "message_media",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("conversation_id", sa.String(36), sa.ForeignKey("conversations.id"), nullable=False),
        sa.Column("message_id", sa.String(36), sa.ForeignKey("messages.id"), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("mime", sa.String(50), nullable=False),
        sa.Column("size", sa.Integer, nullable=False),
        sa.Column("data", sa.LargeBinary().with_variant(mysql.LONGBLOB(), "mysql"), nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_message_media_tenant_id", "message_media", ["tenant_id"])
    op.create_index("ix_message_media_conversation_id", "message_media", ["conversation_id"])
    op.create_index("ix_message_media_message_id", "message_media", ["message_id"])


def downgrade():
    op.drop_table("message_media")
