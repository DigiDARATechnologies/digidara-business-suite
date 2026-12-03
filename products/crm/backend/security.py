"""Cross-cutting HTTP hardening for the CRM API.

Everything here is deliberately framework-level so individual routes only opt
in with a decorator:

* ``apply_security_headers`` -- HSTS, CSP, X-Frame-Options, nosniff,
  Permissions-Policy, Referrer-Policy and no-store caching on every API reply.
* ``guard_json_body`` -- rejects malformed, scalar or pathologically nested
  JSON before it reaches a handler (prevents 500s and type confusion).
* ``throttle`` -- per-user fixed-window limits backed by the existing
  ``auth_rate_limits`` table, so limits hold across every Gunicorn worker.
* ``attachment_disposition`` -- RFC 6266/5987 safe download headers.
* ``validate_json`` -- strict Pydantic schemas for sensitive write endpoints.
"""

import re
import time
import unicodedata
from datetime import datetime, timezone
from functools import wraps
from urllib.parse import quote

from flask import current_app, g, jsonify, request
from pydantic import BaseModel, ValidationError
from werkzeug.utils import secure_filename


API_CONTENT_SECURITY_POLICY = (
    "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
)
SECURITY_HEADERS = {
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    "X-Frame-Options": "DENY",
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": API_CONTENT_SECURITY_POLICY,
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Cross-Origin-Opener-Policy": "same-origin",
}

WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
MAX_JSON_DEPTH = 32
# Machine-to-machine ingestion endpoints that document a top-level JSON array.
JSON_ARRAY_ALLOWED_PATHS = (
    re.compile(r"^/api/integrations/leads/?$"),
    re.compile(r"^/api/integrations/inbound/[^/]+/?$"),
)


def apply_security_headers(response):
    for name, value in SECURITY_HEADERS.items():
        # setdefault keeps stricter per-route values (e.g. sandboxed downloads).
        response.headers.setdefault(name, value)
    if request.path.startswith("/api/") and "Cache-Control" not in response.headers:
        # CRM responses carry personal data; never let shared caches keep them.
        response.headers["Cache-Control"] = "no-store"
        response.headers.setdefault("Pragma", "no-cache")
    return response


def _json_depth(value, limit):
    stack = [(value, 1)]
    while stack:
        current, depth = stack.pop()
        if depth > limit:
            return depth
        if isinstance(current, dict):
            stack.extend((item, depth + 1) for item in current.values())
        elif isinstance(current, list):
            stack.extend((item, depth + 1) for item in current)
    return 0


def guard_json_body():
    if request.method not in WRITE_METHODS or not request.path.startswith("/api/"):
        return None
    if not request.is_json or not request.get_data(cache=True):
        return None
    payload = request.get_json(silent=True, cache=True)
    if payload is None:
        return jsonify({"message": "Request body must be valid JSON."}), 400
    if isinstance(payload, list):
        if not any(pattern.match(request.path) for pattern in JSON_ARRAY_ALLOWED_PATHS):
            return jsonify({"message": "Request body must be a JSON object."}), 400
    elif not isinstance(payload, dict):
        return jsonify({"message": "Request body must be a JSON object."}), 400
    if _json_depth(payload, MAX_JSON_DEPTH):
        return jsonify({"message": "Request body is nested too deeply."}), 400
    return None


def init_app(app):
    app.before_request(guard_json_body)
    app.after_request(apply_security_headers)


# --------------------------------------------------------------------------
# Rate limiting
# --------------------------------------------------------------------------

def _limit_value(config_key, default):
    match = re.match(r"\s*(\d+)", str(current_app.config.get(config_key) or default))
    return max(1, int(match.group(1))) if match else default


def consume_rate_limit(scope, key, limit, window_seconds):
    """Count one hit; return seconds to wait when over ``limit`` else 0."""
    from extensions import db
    from models import AuthRateLimit
    from routes.auth import increment_rate_bucket

    window_seconds = max(10, int(window_seconds))
    now_epoch = time.time()
    window_id = int(now_epoch // window_seconds)
    expires_epoch = (window_id + 1) * window_seconds
    now = datetime.fromtimestamp(now_epoch, timezone.utc).replace(tzinfo=None)
    expires_at = datetime.fromtimestamp(expires_epoch, timezone.utc).replace(tzinfo=None)
    row = increment_rate_bucket(scope, key, window_id, expires_at, now)
    limited = row.attempts > limit
    AuthRateLimit.query.filter(AuthRateLimit.expires_at <= now).delete(synchronize_session=False)
    db.session.commit()
    return max(1, int(expires_epoch - now_epoch)) if limited else 0


def rate_limits_active():
    config = current_app.config
    if not config.get("API_RATE_LIMITS_ENABLED", True):
        return False
    # Mirrors the auth limiter: the wider suite runs with TESTING=True and must
    # not be throttled by unrelated repeated calls. Dedicated tests opt in.
    return not config.get("TESTING") or bool(config.get("API_RATE_LIMITS_IN_TESTING"))


def throttle(scope, limit_key, default_limit, window_key, default_window, message):
    """Per-user limit. Apply *below* the auth decorator so the user is known."""
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if rate_limits_active():
                from flask_jwt_extended import get_jwt_identity
                identity = get_jwt_identity()
                tenant_id = getattr(g, "tenant_id", None) or 0
                key = f"{tenant_id}:{identity or request.remote_addr or 'anonymous'}"
                retry_after = consume_rate_limit(
                    scope,
                    key,
                    _limit_value(limit_key, default_limit),
                    int(current_app.config.get(window_key) or default_window),
                )
                if retry_after:
                    response = jsonify({"message": message, "code": "rate_limited", "retry_after": retry_after})
                    response.status_code = 429
                    response.headers["Retry-After"] = str(retry_after)
                    return response
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def throttle_ai_chat(fn):
    return throttle(
        "ai_chat", "AI_CHAT_RATE_LIMIT", 20, "AI_CHAT_RATE_WINDOW_SECONDS", 60,
        "You're sending AI questions too quickly. Please wait a moment and try again.",
    )(fn)


def throttle_export(fn):
    return throttle(
        "data_export", "EXPORT_RATE_LIMIT", 5, "EXPORT_RATE_WINDOW_SECONDS", 600,
        "Export limit reached. Please wait a few minutes before exporting again.",
    )(fn)


# --------------------------------------------------------------------------
# Download headers
# --------------------------------------------------------------------------

def clean_filename(value, fallback="download"):
    """Strip control characters and path components from a display name."""
    name = unicodedata.normalize("NFC", str(value or ""))
    name = "".join(ch for ch in name if unicodedata.category(ch)[0] != "C")
    name = re.split(r"[\\/]", name)[-1].strip().strip(".")
    return name[:180] or fallback


def attachment_disposition(filename, fallback="download"):
    display = clean_filename(filename, fallback)
    ascii_name = secure_filename(display) or fallback
    return f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(display, safe='')}"


# --------------------------------------------------------------------------
# Schema validation
# --------------------------------------------------------------------------

def _validation_message(error):
    first = error.errors()[0] if error.errors() else {}
    field = ".".join(str(part) for part in first.get("loc", ()) if part != "__root__")
    if first.get("type") == "extra_forbidden":
        return f"Unexpected field: {field}."
    if field:
        return f"Invalid value for {field.replace('_', ' ')}."
    return "Invalid request body."


def validate_json(schema: type[BaseModel]):
    """Validate the JSON body against ``schema`` before the view runs.

    The validated model is exposed as ``g.validated``; the view may keep using
    ``request.get_json()`` since validation does not change accepted values.
    """
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            payload = request.get_json(silent=True)
            if payload is None:
                payload = {}
            if not isinstance(payload, dict):
                return jsonify({"message": "Request body must be a JSON object."}), 400
            try:
                g.validated = schema.model_validate(payload)
            except ValidationError as error:
                return jsonify({"message": _validation_message(error)}), 400
            return fn(*args, **kwargs)
        return wrapper
    return decorator
