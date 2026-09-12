"""
JWT Authentication Middleware for DigiDARA People
=================================================
Uses Flask's before_request hook to globally validate JWT tokens.
Public routes are whitelisted and skip validation.
"""

import jwt
from flask import request, jsonify, g
from functools import wraps
from config import Config
from db import get_db_connection
from authorization import ROLE_PERMISSIONS, require_permission
from session_security import session_is_current, family_is_active, security_event


# ─── Load Secret ─────────────────────────────────────────────────────────────

def get_jwt_secret():
    return Config.JWT_SECRET


# ─── Public Routes (no auth needed) ─────────────────────────────────────────

PUBLIC_ROUTES = {
    ("POST", "/api/login"),
    ("POST", "/api/refresh-token"),
    ("POST", "/api/logout"),
    ("POST", "/api/signup"),
    ("POST", "/api/reset-password"),
    ("POST", "/api/forgot-password"),
    ("POST", "/api/verify-reset-token"),
    ("POST", "/api/reset-password-now"),
    ("POST", "/api/activate-account"),
    ("POST", "/api/contact"),
    ("POST", "/api/chatbot/chat"),
    ("POST", "/api/chatbot/public"),
    ("GET",  "/api/whatsapp/webhook"),
    ("POST", "/api/whatsapp/webhook"),
    ("GET",  "/api/health"),
    ("GET",  "/api/ready"),
}

PUBLIC_PREFIXES = []


def is_public(method: str, path: str) -> bool:
    """Return True if this route is publicly accessible (no auth needed)."""
    if request.method == "OPTIONS":
        return True
    
    # Exact match check
    if (method, path) in PUBLIC_ROUTES:
        print(f"DEBUG: Whitelist Match (Exact): {method} {path}")
        return True
    
    # Prefix check
    for prefix in PUBLIC_PREFIXES:
        if path.startswith(prefix):
            print(f"DEBUG: Whitelist Match (Prefix): {path} starts with {prefix}")
            return True
            
    return False


# ─── Middleware Registration ─────────────────────────────────────────────────

def register_auth_middleware(app):
    """
    Register global JWT validation middleware on the Flask app.
    Call this once in app.py after creating the Flask instance.
    """

    @app.after_request
    def log_existing_password_events(response):
        # These existing writers are revoked atomically by migration 004's user
        # trigger. Keep event logging local to authentication, without rewriting
        # either business endpoint or logging submitted password data.
        if response.status_code == 200 and request.endpoint in (
                'employees.update_password', 'settings.update_admin_password'):
            security_event('password_event_global_revocation')
        return response

    @app.before_request
    def validate_jwt_token():
        path   = request.path
        method = request.method

        # Skip authentication for public routes and OPTIONS (CORS preflight)
        if is_public(method, path):
            return None

        # Only enforce auth on /api/* routes
        if not path.startswith("/api/"):
            return None

        # Extract token from Authorization header: "Bearer <token>"
        auth_header = request.headers.get("Authorization", "")
        token = auth_header.replace("Bearer ", "").strip()

        if not token:
            return jsonify({
                "success": False,
                "error": "Authentication required. Please log in.",
                "code": "NO_TOKEN"
            }), 401

        try:
            print(f"--- [AUTH] Decoding Token... ---")
            payload = jwt.decode(
                token,
                get_jwt_secret(),
                algorithms=["HS256"]
            )
            g.current_user = payload
            g.user_id   = payload.get("user_id")
            membership_id = payload.get("membership_id")
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            try:
                if membership_id:
                    cursor.execute("""
                        SELECT tm.*, t.slug AS tenant_slug, t.status AS tenant_status, u.account_status, u.password_hash, e.status AS employee_status
                        FROM tenant_memberships tm JOIN tenants t ON t.id=tm.tenant_id
                        JOIN users u ON u.id=tm.user_id
                        LEFT JOIN employees e ON e.id=tm.employee_id AND e.tenant_id=tm.tenant_id
                        WHERE tm.id=%s AND tm.user_id=%s
                    """, (membership_id, g.user_id))
                else:
                    cursor.execute("""
                        SELECT tm.*, t.slug AS tenant_slug, t.status AS tenant_status, u.account_status, u.password_hash, e.status AS employee_status
                        FROM tenant_memberships tm JOIN tenants t ON t.id=tm.tenant_id
                        JOIN users u ON u.id=tm.user_id
                        LEFT JOIN employees e ON e.id=tm.employee_id AND e.tenant_id=tm.tenant_id
                        WHERE tm.user_id=%s ORDER BY tm.id ASC LIMIT 2
                    """, (g.user_id,))
                rows = cursor.fetchall()
                active_family = family_is_active(cursor, payload)
            finally:
                cursor.close()
                conn.close()
            if len(rows) != 1:
                return jsonify({"success": False, "error": "Active tenant membership required", "code": "TENANT_CONTEXT_REQUIRED"}), 403
            membership = rows[0]
            if membership["tenant_status"] != "ACTIVE" or membership["status"] != "ACTIVE":
                return jsonify({"success": False, "error": "Tenant access is inactive", "code": "TENANT_INACTIVE"}), 403
            if membership.get("account_status") != "Active" or (membership.get("employee_id") and membership.get("employee_status") != "Active"):
                return jsonify({"success": False, "error": "Account access is inactive", "code": "ACCOUNT_INACTIVE"}), 403
            if not session_is_current(payload, membership.get("password_hash")):
                return jsonify({"success": False, "error": "Please sign in again", "code": "SESSION_REVOKED"}), 401
            if not active_family:
                return jsonify(success=False, error="Please sign in again", code="SESSION_REVOKED"), 401
            g.membership = membership
            g.membership_id = membership["id"]
            g.tenant_id = membership["tenant_id"]
            g.tenant_slug = membership["tenant_slug"]
            g.employee_id = membership.get("employee_id")
            g.user_role = membership["role"]
            g.permissions = frozenset(ROLE_PERMISSIONS.get(g.user_role, set()))
            print(f"--- [AUTH] Token Decoded. Role: {repr(g.user_role)} ---")
            return None 

        except jwt.ExpiredSignatureError:
            print(f"--- [AUTH] Token Expired ---")
            return jsonify({
                "success": False,
                "error": "Token expired",
                "code": "TOKEN_EXPIRED"
            }), 401

        except jwt.InvalidTokenError as e:
            return jsonify({
                "success": False,
                "error": "Invalid authentication token.",
                "code": "INVALID_TOKEN"
            }), 401


# ─── Role Decorator (optional, for admin-only routes) ────────────────────────

def require_admin(f):
    """Compatibility alias while routes migrate to named permissions."""
    return require_permission("employee.read")(f)
