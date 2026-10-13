"""Durable per-workspace results for external events; no raw payloads or secrets."""
from datetime import datetime
from extensions import db


class IntegrationReceipt(db.Model):
    __tablename__ = "integration_receipts"
    __table_args__ = (db.UniqueConstraint("crm_tenant_id", "source_system", "event_id", name="uq_integration_receipt_event"),)
    id = db.Column(db.Integer, primary_key=True)
    crm_tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id"), nullable=False)
    source_system = db.Column(db.String(40), nullable=False)
    event_id = db.Column(db.String(190), nullable=False)
    result_json = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
