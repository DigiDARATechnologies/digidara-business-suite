import base64
import binascii
import re
from datetime import date, datetime
from functools import wraps
from flask import abort, g, has_app_context, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from extensions import db
from models import ActivityLog, Tenant, User
from permissions import has_permission


CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
IMAGE_DATA_URL_RE = re.compile(r"^data:image/(png|jpeg|webp);base64,([A-Za-z0-9+/]+={0,2})$")
MAX_PROFILE_IMAGE_BYTES = 1024 * 1024


def csv_safe(value):
    """Return a spreadsheet-safe CSV cell without changing non-text values."""
    if not isinstance(value, str):
        return value
    return f"'{value}" if value.startswith(CSV_FORMULA_PREFIXES) else value


def validate_profile_image(value):
    """Validate and return a small browser-safe profile image data URL."""
    value = str(value or "").strip()
    if not value:
        return None
    match = IMAGE_DATA_URL_RE.fullmatch(value)
    if not match:
        raise ValueError("Profile photo must be a PNG, JPG or WebP image.")
    try:
        payload = base64.b64decode(match.group(2), validate=True)
    except (binascii.Error, ValueError):
        raise ValueError("Profile photo contains invalid image data.") from None
    if not payload or len(payload) > MAX_PROFILE_IMAGE_BYTES:
        raise ValueError("Profile photo must be smaller than 1 MB.")
    image_type = match.group(1)
    valid_signature = (
        image_type == "png" and payload.startswith(b"\x89PNG\r\n\x1a\n")
        or image_type == "jpeg" and payload.startswith(b"\xff\xd8\xff")
        or image_type == "webp" and payload.startswith(b"RIFF") and payload[8:12] == b"WEBP"
    )
    if not valid_signature:
        raise ValueError("Profile photo file content is not a valid image.")
    return value


def current_user():
    identity = get_jwt_identity()
    return User.query.get(int(identity)) if identity else None


# Phase 1: CRM has exactly one tenant. This id is the stable, seeded
# "Digidara Legacy" tenant every pre-existing row was backfilled to
# (see migrations/20260916_tenant_isolation.sql and schema.sql).
LEGACY_TENANT_ID = 1


def current_tenant_id():
    """The tenant to stamp on any row being created, everywhere in the
    codebase -- authenticated Flask routes (g.tenant_id, set by
    _load_tenant_context below), background scripts (run_campaigns.py,
    run_followups.py, seed.py), and not-yet-tenant-aware integrations
    endpoints (routes/integrations.py::receive_lead, HMAC-authenticated,
    not login_required, so g.tenant_id is never set there in Phase 1 --
    Phase 3 replaces this call with real per-request tenant resolution
    from the synced payload's tenant_id).

    Falls back to LEGACY_TENANT_ID outside a request context, or inside
    one where tenant resolution hasn't run (e.g. before login_required's
    _load_tenant_context has executed)."""
    if has_app_context():
        return getattr(g, "tenant_id", None) or LEGACY_TENANT_ID
    return LEGACY_TENANT_ID


def tenant_query(model):
    """Phase 2: the tenant-scoping outer filter every list/search query on a
    tenant-owned model must start from. Chain further filters (role-based
    scoped(), status, etc.) on top of this, never instead of it.

    Usage: tenant_query(Lead).filter(Lead.assigned_to == user.id)..."""
    return model.query.filter(model.tenant_id == current_tenant_id())


def tenant_get_or_404(model, object_id):
    """Phase 2: the tenant-scoping replacement for `Model.query.get(id)`.
    Returns the row only if it belongs to the caller's tenant; otherwise
    404s -- never 403, so a guessed/enumerated id from another tenant reveals
    nothing about whether it exists. This is the single most important
    change in Phase 2: numeric auto-increment PKs are trivially enumerable,
    so every by-id lookup must go through this (or tenant_query() for a
    list/filter context) instead of the bare, tenant-blind `.query.get()`."""
    row = model.query.filter(model.id == object_id, model.tenant_id == current_tenant_id()).first()
    if row is None:
        abort(404)
    return row


def _load_tenant_context(user):
    """Resolve the caller's tenant server-side from their user row, reloaded
    from the database every request -- never trusted from a JWT claim or any
    client-supplied value. Matches the "never trust client input" rule every
    sibling product (voice-ai/web-chatbot/people/finance) already follows."""
    if not user.tenant_id:
        return False
    tenant = Tenant.query.get(user.tenant_id)
    if not tenant or tenant.status != "active":
        return False
    g.tenant_id = tenant.id
    g.tenant = tenant
    return True


def verification_error(user):
    if user.email_verification_required and not user.email_verified_at and request.path != "/api/auth/me":
        return jsonify({"message": "Verify your email to continue.", "code": "email_verification_required"}), 403
    return None


def login_required(fn):
    @wraps(fn)
    @jwt_required()
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user or not user.is_active or not _load_tenant_context(user):
            return jsonify({"message": "Unauthorized"}), 401
        error = verification_error(user)
        if error: return error
        return fn(*args, **kwargs)
    return wrapper


def admin_required(fn):
    @wraps(fn)
    @jwt_required()
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user or not user.is_active or not _load_tenant_context(user):
            return jsonify({"message": "Unauthorized"}), 401
        if user.role != "admin":
            return jsonify({"message": "Admin access required"}), 403
        error = verification_error(user)
        if error: return error
        return fn(*args, **kwargs)
    return wrapper


def permission_required(page_key, action="view"):
    def decorator(fn):
        @wraps(fn)
        @jwt_required()
        def wrapper(*args, **kwargs):
            user = current_user()
            if not user or not user.is_active or not _load_tenant_context(user):
                return jsonify({"message": "Unauthorized"}), 401
            error = verification_error(user)
            if error: return error
            if not has_permission(user, page_key, action):
                return jsonify({"message": "Permission denied"}), 403
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def parse_date(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value).date()
    except ValueError:
        return date.fromisoformat(value[:10])


def parse_datetime(value):
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)


def update_model(model, data, allowed):
    for key in allowed:
        if key in data:
            setattr(model, key, data[key])
    return model


def log_activity(user_id, action, entity_type=None, entity_id=None, entity_name=None, meta=None):
    tenant_id = current_tenant_id()
    db.session.add(ActivityLog(
        tenant_id=tenant_id,
        user_id=user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        entity_name=entity_name,
        meta=meta,
    ))
    # Activity history remains the durable audit trail. Administrators also
    # receive a private inbox copy so tenant-wide changes are visible without
    # exposing those events to unrelated staff accounts.
    from services.notification_service import notify_admin_activity
    notification_detail = meta if action in {"lead_status_updated", "leads_status_updated"} else None
    notify_admin_activity(user_id, tenant_id, action, entity_type, entity_name, notification_detail)
