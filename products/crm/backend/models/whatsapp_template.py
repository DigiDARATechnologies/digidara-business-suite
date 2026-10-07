from datetime import datetime

from extensions import db


class WhatsAppTemplate(db.Model):
    __tablename__ = "whatsapp_templates"
    __table_args__ = (
        db.UniqueConstraint("agency_id", "meta_template_id", name="uq_whatsapp_template_agency_meta"),
    )

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id"), nullable=False)
    agency_id = db.Column(db.Integer, index=True)
    meta_template_id = db.Column(db.String(190), nullable=False)
    name = db.Column(db.String(190), nullable=False, index=True)
    language = db.Column(db.String(40), nullable=False)
    category = db.Column(db.String(40))
    status = db.Column(db.String(40), nullable=False, index=True)
    components = db.Column(db.JSON, nullable=False, default=list)
    header_type = db.Column(db.String(40))
    body_text = db.Column(db.Text)
    footer_text = db.Column(db.Text)
    buttons = db.Column(db.JSON)
    source = db.Column(db.String(40), nullable=False, default="meta")
    blueprint_key = db.Column(db.String(100), index=True)
    waba_id = db.Column(db.String(190), index=True)
    rejection_reason = db.Column(db.Text)
    sample_values = db.Column(db.JSON)
    sample_media_handle = db.Column(db.Text)
    sample_media_filename = db.Column(db.String(255))
    is_campaign_eligible = db.Column(db.Boolean, nullable=False, default=True)
    submitted_at = db.Column(db.DateTime)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    last_synced_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            column.name: (getattr(self, column.name).isoformat() if hasattr(getattr(self, column.name), "isoformat") else getattr(self, column.name))
            for column in self.__table__.columns
        }


class WhatsAppTemplateTrigger(db.Model):
    __tablename__ = "whatsapp_template_triggers"
    __table_args__ = (db.UniqueConstraint("tenant_id", "event_key", name="uq_whatsapp_trigger_tenant_event"),)

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id"), nullable=False, index=True)
    event_key = db.Column(db.String(80), nullable=False)
    enabled = db.Column(db.Boolean, nullable=False, default=False)
    template_id = db.Column(db.Integer, db.ForeignKey("whatsapp_templates.id", ondelete="SET NULL"))
    variable_mapping = db.Column(db.JSON)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    template = db.relationship("WhatsAppTemplate")

    def to_dict(self):
        return {
            "id": self.id, "event_key": self.event_key, "enabled": bool(self.enabled),
            "template_id": self.template_id, "variable_mapping": self.variable_mapping or {},
            "template": self.template.to_dict() if self.template else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class WhatsAppTemplateAudit(db.Model):
    __tablename__ = "whatsapp_template_audit_events"

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id"), nullable=False, index=True)
    template_id = db.Column(db.Integer, db.ForeignKey("whatsapp_templates.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type = db.Column(db.String(80), nullable=False)
    from_status = db.Column(db.String(40))
    to_status = db.Column(db.String(40))
    detail = db.Column(db.JSON)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class WhatsAppTemplateMedia(db.Model):
    __tablename__ = "whatsapp_template_media"

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id"), nullable=False, index=True)
    template_id = db.Column(db.Integer, db.ForeignKey("whatsapp_templates.id", ondelete="CASCADE"), index=True)
    filename = db.Column(db.String(255), nullable=False)
    mime_type = db.Column(db.String(100), nullable=False)
    meta_handle = db.Column(db.Text, nullable=False)
    purpose = db.Column(db.String(40), nullable=False, default="review_sample")
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
