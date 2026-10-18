"""Authorization helpers for DigiDARA's cross-tenant administration area."""
from extensions import db
from models import Tenant
from services.plan_service import INTERNAL_COMPANY_EMAIL


def is_super_admin(user):
    if not user or not user.is_active or user.role != "admin":
        return False
    if str(user.email or "").strip().lower() != INTERNAL_COMPANY_EMAIL:
        return False
    if user.email_verification_required and not user.email_verified_at:
        return False
    tenant = db.session.get(Tenant, user.tenant_id) if user.tenant_id else None
    return bool(tenant and tenant.status == "active" and tenant.billing_exempt)
