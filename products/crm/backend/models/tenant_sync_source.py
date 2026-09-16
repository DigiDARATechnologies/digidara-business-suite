from datetime import datetime
from extensions import db


class TenantSyncSource(db.Model):
    """Maps a voice-ai/web-chatbot tenant id to the CRM tenant its synced
    leads belong to. Those products are themselves multi-tenant, so a
    payload landing on CRM's shared /api/integrations/leads endpoint (or
    an outbound "Sync X Leads" click) must say which of their tenants it
    means -- this table is that mapping, one row per (source_system,
    external tenant). Unmapped/missing falls back to the legacy CRM
    tenant -- see routes/integrations.py::resolve_crm_tenant."""

    __tablename__ = "tenant_sync_sources"
    __table_args__ = (
        db.UniqueConstraint("source_system", "source_tenant_id", name="uq_tenant_sync_source"),
    )

    id = db.Column(db.Integer, primary_key=True)
    crm_tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id"), nullable=False)
    source_system = db.Column(db.String(40), nullable=False)
    source_tenant_id = db.Column(db.String(190), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            c.name: (getattr(self, c.name).isoformat() if hasattr(getattr(self, c.name), "isoformat") else getattr(self, c.name))
            for c in self.__table__.columns
        }
