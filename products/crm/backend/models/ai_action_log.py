import json
from datetime import datetime
from extensions import db


class AIActionLog(db.Model):
    """Dedicated, unpruned audit trail for AI-proposed and AI-executed CRM writes.

    Kept separate from AIInteraction (the chat log), which is actively pruned
    by prune_chat_history() and therefore unsafe as the sole record of a
    write the AI initiated.
    """

    __tablename__ = "ai_action_logs"
    __table_args__ = (db.UniqueConstraint("tenant_id", "requested_by", "idempotency_key", name="uq_ai_action_logs_idempotency"),)

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id"), nullable=False)
    conversation_id = db.Column(db.String(64), index=True)
    interaction_id = db.Column(db.Integer, db.ForeignKey("ai_interactions.id"))
    requested_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    tool = db.Column(db.String(40), nullable=False)
    target_type = db.Column(db.String(20), nullable=False)
    target_id = db.Column(db.Integer)
    payload = db.Column(db.Text, nullable=False)
    summary = db.Column(db.Text)
    original_instruction = db.Column(db.Text)
    requester_role = db.Column(db.String(40))
    status = db.Column(db.String(20), nullable=False, default="proposed")
    status_reason = db.Column(db.Text)
    result_summary = db.Column(db.Text)
    risk_level = db.Column(db.String(20), nullable=False, default="medium")
    permission_page = db.Column(db.String(40))
    permission_action = db.Column(db.String(40))
    idempotency_key = db.Column(db.String(80))
    confirmed_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    confirmed_at = db.Column(db.DateTime)
    cancelled_at = db.Column(db.DateTime)
    failed_at = db.Column(db.DateTime)
    expires_at = db.Column(db.DateTime)
    before_snapshot = db.Column(db.Text)
    after_snapshot = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    executed_at = db.Column(db.DateTime)
    requested_by_user = db.relationship("User", foreign_keys=[requested_by])
    confirmed_by_user = db.relationship("User", foreign_keys=[confirmed_by])

    def to_dict(self):
        data = {
            c.name: (getattr(self, c.name).isoformat() if hasattr(getattr(self, c.name), "isoformat") else getattr(self, c.name))
            for c in self.__table__.columns
        }
        try:
            data["changes"] = json.loads(self.payload) if self.payload else {}
        except (TypeError, ValueError):
            data["changes"] = {}
        data.pop("payload", None)
        for key in ("before_snapshot", "after_snapshot"):
            try:
                data[key.removesuffix("_snapshot")] = json.loads(data.get(key)) if data.get(key) else None
            except (TypeError, ValueError):
                data[key.removesuffix("_snapshot")] = None
            data.pop(key, None)
        data["requested_by_name"] = self.requested_by_user.name if self.requested_by_user else None
        return data
