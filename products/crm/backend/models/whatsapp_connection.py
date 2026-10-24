from datetime import datetime
from extensions import db

class WhatsAppConnection(db.Model):
    __tablename__ = "whatsapp_connections"
    tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id"), primary_key=True)
    waba_id = db.Column(db.String(64), nullable=False, unique=True)
    phone_number_id = db.Column(db.String(64), nullable=False, unique=True)
    display_phone_number = db.Column(db.String(80), nullable=False)
    business_name = db.Column(db.String(255), nullable=False, default="")
    connected_at = db.Column(db.DateTime, nullable=True)
