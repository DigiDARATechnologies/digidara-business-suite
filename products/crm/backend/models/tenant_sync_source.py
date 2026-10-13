from datetime import datetime
from extensions import db


class TenantSyncSource(db.Model):
    """Maps a voice-ai/web-chatbot tenant id to the CRM tenant its synced
    leads belong to. Those products are themselves multi-tenant, so a
    payload landing on CRM's shared /api/integrations/leads endpoint (or
    an outbound "Sync X Leads" click) must say which of their tenants it
    means -- this table is that mapping, one row per (source_system,
    external tenant). Unmapped or missing source tenants are rejected;
    no default CRM tenant is permitted."""

    __tablename__ = "tenant_sync_sources"
    __table_args__ = (
        db.UniqueConstraint("source_system", "source_tenant_id", name="uq_tenant_sync_source"),
        db.UniqueConstraint("crm_tenant_id", "source_system", name="uq_crm_tenant_sync_source"),
    )

    id = db.Column(db.Integer, primary_key=True)
    crm_tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id"), nullable=False)
    source_system = db.Column(db.String(40), nullable=False)
    source_tenant_id = db.Column(db.String(190), nullable=False)
    # Display-only: the source product's own workspace name, as reported when
    # the link was made through the one-time connect code (Settings page).
    source_tenant_name = db.Column(db.String(190), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            c.name: (getattr(self, c.name).isoformat() if hasattr(getattr(self, c.name), "isoformat") else getattr(self, c.name))
            for c in self.__table__.columns
        }


class IntegrationConnectCode(db.Model):
    """One-time code a CRM admin generates in Settings so a source product's
    admin can link their own workspace to this CRM tenant. Only the SHA-256
    hash is stored; the plaintext is shown once to the CRM admin."""

    __tablename__ = "integration_connect_codes"

    id = db.Column(db.Integer, primary_key=True)
    crm_tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id"), nullable=False)
    source_system = db.Column(db.String(40), nullable=False)
    code_hash = db.Column(db.String(64), nullable=False, unique=True)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    expires_at = db.Column(db.DateTime, nullable=False)
    used_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
