"""Instagram comment automation: per-reel rules and handled-comment log."""
from alembic import op

revision = "0046_ig_comment_automation"
down_revision = "0045_lead_webhook"
branch_labels = None
depends_on = None


def upgrade():
    from models import InstagramCommentEvent, InstagramCommentRule
    bind = op.get_bind()
    InstagramCommentRule.__table__.create(bind, checkfirst=True)
    InstagramCommentEvent.__table__.create(bind, checkfirst=True)


def downgrade():
    op.drop_table("instagram_comment_events")
    op.drop_table("instagram_comment_rules")
