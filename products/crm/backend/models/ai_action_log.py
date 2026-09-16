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
    status = db.Column(db.String(20), nullable=False, default="proposed")
    status_reason = db.Column(db.Text)
    result_summary = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    executed_at = db.Column(db.DateTime)
    requested_by_user = db.relationship("User", foreign_keys=[requested_by])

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
        return data
