from datetime import datetime

from extensions import db


class InboundWebhook(db.Model):
    """A workspace's private incoming-lead URL (Settings > Connected Products).

    Outside tools (website forms, Zapier, Make, ...) POST leads to
    /api/integrations/inbound/<token>; the token alone identifies the CRM
    workspace. Only its SHA-256 hash is stored -- the full URL is shown to the
    admin once when generated. One per workspace; regenerating replaces it.
    """

    __tablename__ = "inbound_webhooks"

    id = db.Column(db.Integer, primary_key=True)
    crm_tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id"), nullable=False, unique=True)
    token_hash = db.Column(db.String(64), nullable=False, unique=True)
    token_hint = db.Column(db.String(8), nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_used_at = db.Column(db.DateTime, nullable=True)
    use_count = db.Column(db.Integer, nullable=False, default=0)
