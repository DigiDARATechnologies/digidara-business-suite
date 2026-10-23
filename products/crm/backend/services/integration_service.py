from flask import current_app

from extensions import db
from models import Integration
from routes.utils import current_tenant_id


PROVIDERS = {
    "gmail": {"name": "Gmail", "type": "email"},
    "whatsapp": {"name": "WhatsApp", "type": "whatsapp"},
}


def configured_agency_id():
    value = current_app.config.get("CRM_AGENCY_ID")
    return int(value) if value not in (None, "") else None


def integration_record(provider, active_only=True, tenant_id=None):
    definition = PROVIDERS.get(provider)
    if not definition:
        return None
    query = Integration.query.filter_by(type=definition["type"], tenant_id=tenant_id or current_tenant_id())
    if active_only:
        query = query.filter_by(is_active=True)
    agency_id = configured_agency_id()
    if agency_id is not None:
        exact = query.filter_by(agency_id=agency_id).order_by(Integration.id.desc()).first()
        if exact:
            return exact
    shared = query.filter_by(agency_id=None).order_by(Integration.id.desc()).first()
    return shared


def integration_config(provider, tenant_id=None):
    record = integration_record(provider, tenant_id=tenant_id)
    config = dict(record.config or {}) if record else {}
    if provider == "whatsapp" and config.get("encrypted_api_key"):
        from services.integration_crypto import decrypt
        config["api_key"] = decrypt(config["encrypted_api_key"])
    return config


def agency_integration_configs(provider, exclude_tenant_id=None):
    """Return configured agency fallbacks without exposing them through an API."""
    definition = PROVIDERS.get(provider)
    if not definition:
        return []
    query = Integration.query.filter_by(type=definition["type"], is_active=True)
    agency_id = configured_agency_id()
    if agency_id is not None:
        query = query.filter_by(agency_id=agency_id)
    else:
        query = query.filter(Integration.agency_id.is_(None))
    if exclude_tenant_id is not None:
        query = query.filter(Integration.tenant_id != exclude_tenant_id)
    return [
        dict(record.config or {})
        for record in query.order_by(Integration.updated_at.desc(), Integration.id.desc()).all()
    ]


def save_integration_config(provider, updates):
    definition = PROVIDERS[provider]
    agency_id = configured_agency_id()
    record = Integration.query.filter_by(type=definition["type"], agency_id=agency_id, tenant_id=current_tenant_id()).first()
    if not record:
        record = Integration(
            name=definition["name"],
            type=definition["type"],
            agency_id=agency_id,
            is_active=True,
            config={},
            tenant_id=current_tenant_id(),
        )
        db.session.add(record)
    config = dict(record.config or {})
    updates = dict(updates)
    if provider == "whatsapp" and updates.get("api_key"):
        from services.integration_crypto import encrypt
        updates["encrypted_api_key"] = encrypt(updates.pop("api_key"))
        config.pop("api_key", None)
        config.pop("access_token", None)
    config.update({key: value for key, value in updates.items() if value not in (None, "")})
    record.name = definition["name"]
    record.is_active = True
    record.config = config
    return record
