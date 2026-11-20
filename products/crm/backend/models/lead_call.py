"""CRM-owned human call attempts. No Voice AI database dependencies."""
import json
import uuid
from datetime import datetime
from extensions import db
from sqlalchemy.dialects.mysql import INTEGER, MEDIUMTEXT

OWNER_ID = db.Integer().with_variant(INTEGER(unsigned=True), "mysql")
LONG_TEXT = db.Text().with_variant(MEDIUMTEXT(), "mysql")


class LeadCall(db.Model):
    __tablename__ = "lead_calls"
    __table_args__ = (
        db.UniqueConstraint("tenant_id", "idempotency_key", name="uq_lead_call_request"),
        db.Index("ix_lead_call_jobs", "processing_status", "job_due_at"),
        db.Index("ix_lead_calls_live", "ended_at", "created_at"),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},
    )
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = db.Column(OWNER_ID, db.ForeignKey("tenants.id"), nullable=False, index=True)
    lead_id = db.Column(OWNER_ID, db.ForeignKey("leads.id", ondelete="SET NULL"), index=True)
    staff_id = db.Column(OWNER_ID, db.ForeignKey("users.id"), nullable=False)
    initiator_id = db.Column(OWNER_ID, db.ForeignKey("users.id"), nullable=False)
    staff_name = db.Column(db.Text, nullable=False)
    initiator_name = db.Column(db.Text, nullable=False)
    lead_name = db.Column(db.Text, nullable=False)
    staff_phone = db.Column(db.String(20), nullable=False)
    lead_phone = db.Column(db.String(20), nullable=False)
    caller_id = db.Column(db.String(20), nullable=False)
    idempotency_key = db.Column(db.String(64), nullable=False)
    # Nullable unique keys serialize requests across processes, not just browser clicks.
    active_lead_key = db.Column(db.String(80), unique=True)
    active_staff_key = db.Column(db.String(80), unique=True)
    status = db.Column(db.String(32), nullable=False, default="preparing")
    outcome = db.Column(db.String(32))
    staff_status = db.Column(db.String(32), default="pending")
    lead_status = db.Column(db.String(32), default="not_dialed")
    staff_request_id = db.Column(db.String(80))
    staff_call_id = db.Column(db.String(80), unique=True)
    lead_call_id = db.Column(db.String(80), unique=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    staff_answered_at = db.Column(db.DateTime)
    connected_at = db.Column(db.DateTime)
    ended_at = db.Column(db.DateTime)
    duration_seconds = db.Column(db.Integer, default=0)
    end_requested = db.Column(db.Boolean, default=False, nullable=False)
    last_error = db.Column(db.String(200))
    recording_id = db.Column(db.String(100))
    recording_status = db.Column(db.String(24), default="pending", nullable=False)
    recording_path = db.Column(db.Text)
    transcript = db.Column(LONG_TEXT)
    analysis_json = db.Column(LONG_TEXT)
    processing_status = db.Column(db.String(24), default="awaiting_recording", nullable=False)
    processing_attempts = db.Column(db.Integer, default=0, nullable=False)
    job_due_at = db.Column(db.DateTime)
    job_lease_until = db.Column(db.DateTime)
    job_token = db.Column(db.String(36))

    def public(self):
        def stamp(value):
            return value.isoformat() + "Z" if value else None
        return {
            "id": self.id, "lead_id": self.lead_id, "staff_name": self.staff_name,
            "provider": "tely" if self.caller_id == "tely" else "crm",
            "staff_id": self.staff_id, "initiator_name": self.initiator_name,
            "initiator_id": self.initiator_id, "lead_name": self.lead_name,
            "status": self.status, "outcome": self.outcome, "active": self.ended_at is None,
            "staff_status": self.staff_status, "lead_status": self.lead_status,
            "created_at": stamp(self.created_at), "connected_at": stamp(self.connected_at),
            "ended_at": stamp(self.ended_at), "duration_seconds": self.duration_seconds,
            "recording_status": self.recording_status, "processing_status": self.processing_status,
            "transcript": self.transcript, "analysis": json.loads(self.analysis_json) if self.analysis_json else None,
            "message": self.last_error,
        }
