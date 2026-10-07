from extensions import db
from models import Role


def ensure_system_roles(tenant_id):
    """Provision roles in the caller's signup transaction."""
    for key, label in (("admin", "Administrator"), ("staff", "Staff")):
        if not Role.query.filter_by(tenant_id=tenant_id, key=key).first():
            db.session.add(Role(tenant_id=tenant_id, key=key, label=label, is_system=1, is_active=1))
