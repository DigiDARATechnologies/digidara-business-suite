from datetime import datetime
import json
from extensions import db


class Lead(db.Model):
    __tablename__ = "leads"

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id"), nullable=False)
    name = db.Column(db.Text, nullable=False)
    phone = db.Column(db.Text, nullable=False)
    email = db.Column(db.Text)
    company = db.Column(db.Text)
    service = db.Column(db.Text, nullable=False)
    lead_category = db.Column(db.Text, default="course")
    lead_form_key = db.Column(db.Text)
    qualification = db.Column(db.Text)
    program_duration = db.Column(db.Text)
    course_name = db.Column(db.Text)
    internship_name = db.Column(db.Text)
    business_name = db.Column(db.Text)
    business_requirement = db.Column(db.Text)
    source = db.Column(db.Text, default="website")
    tag = db.Column(db.Text, default="new")
    status = db.Column(db.Text, default="new")
    deal_value = db.Column(db.Integer, default=0)
    probability = db.Column(db.Integer, default=10)
    expected_close_date = db.Column(db.Date)
    lost_reason = db.Column(db.Text)
    lost_reason_detail = db.Column(db.Text)
    assigned_to = db.Column(db.Integer, db.ForeignKey("users.id"))
    notes = db.Column(db.Text)
    lead_type = db.Column(db.Text, default="Unclassified")
    lead_type_status = db.Column(db.Text, default="pending")
    lead_type_error = db.Column(db.Text)
    lead_type_classified_at = db.Column(db.DateTime)
    custom_fields_json = db.Column(db.Text)
    ai_score = db.Column(db.Integer)
    ai_reason = db.Column(db.Text)
    ai_score_factors = db.Column(db.Text)
    ai_scored_at = db.Column(db.DateTime)
    ai_next_best_action = db.Column(db.Text)
    city = db.Column(db.Text)
    destination = db.Column(db.Text)
    travel_date = db.Column(db.Date)
    marketing_opt_in = db.Column(db.Boolean)
    marketing_opt_in_at = db.Column(db.DateTime)
    marketing_opt_in_source = db.Column(db.Text)
    whatsapp_opt_in = db.Column(db.Boolean)
    opted_out = db.Column(db.Boolean, nullable=False, default=False)
    opted_out_at = db.Column(db.DateTime)
    opted_out_reason = db.Column(db.Text)
    last_marketing_message_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_contacted = db.Column(db.DateTime)
    ai_followup_enabled = db.Column(db.Boolean, default=True)
    ai_followup_paused_reason = db.Column(db.Text)
    ai_preferred_channel = db.Column(db.Text)
    ai_last_followup_at = db.Column(db.DateTime)
    ai_next_followup_at = db.Column(db.DateTime)
    ai_followup_count = db.Column(db.Integer, default=0)
    ai_engagement_score = db.Column(db.Integer, default=0)
    ai_followup_outcome = db.Column(db.Text)
    ai_followup_stop_reason = db.Column(db.Text)
    ai_followup_stopped_at = db.Column(db.DateTime)
    source_system = db.Column(db.Text)
    source_channel = db.Column(db.String(20))
    external_id = db.Column(db.Text)
    external_created_at = db.Column(db.DateTime)
    assigned_user = db.relationship("User", foreign_keys=[assigned_to])

    def to_dict(self):
        payload = {
            c.name: (getattr(self, c.name).isoformat() if hasattr(getattr(self, c.name), "isoformat") else getattr(self, c.name))
            for c in self.__table__.columns
        }
        try:
            custom = json.loads(self.custom_fields_json or "{}")
            if isinstance(custom, dict):
                # Saved columns are the source of truth. Legacy/imported custom
                # JSON can hold stale copies of core fields (name, assigned_to,
                # status...) that must never mask an edit made in the CRM.
                payload.update({key: value for key, value in custom.items() if key not in payload})
        except (TypeError, json.JSONDecodeError):
            pass
        payload.pop("custom_fields_json", None)
        # Assignment is canonical relational data. Legacy/custom payloads may
        # contain an `assigned_name` key and must never mask the saved owner.
        payload["assigned_name"] = (
            self.assigned_user.name
            if self.assigned_user and self.assigned_user.tenant_id == self.tenant_id
            else None
        )
        return payload
