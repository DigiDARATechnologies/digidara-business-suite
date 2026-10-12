"""Google sign-in for users an administrator already invited.

Flow
1. GET  /api/auth/google/start?portal=admin|employee[&tenant_slug=]
   -> stores a single-use transaction (hashed state + nonce) and redirects to Google.
2. GET  /api/auth/google/callback  (Google redirects here)
   -> consumes the transaction BEFORE talking to Google (no replay), exchanges
      the code, verifies the ID token, finds the invited user by verified email
      (or by an already-linked Google account), links the Google account on
      first use, and redirects the browser to
      /auth/google/complete#code=<one-time code>.
3. POST /api/auth/google/exchange {"code": ...}
   -> swaps the one-time code (single use, ~60 s) for the normal People session,
      the same payload POST /api/login returns.

Unknown Google accounts are refused on sign-in.

New companies (GOOGLE_TENANT_SIGNUP_ENABLED=1):
   GET /api/auth/google/signup/start?company=<name>
   -> same transaction (portal "signup") carrying the company name; after Google
      confirms the owner, the callback creates the workspace, the owner as
      Company Admin (employee + user + membership + Google link), a
      "Management" department and the company profile -- in one transaction --
      and signs the owner in. A Google account/email that already belongs to a
      People user is refused (sign in instead); no existing data is ever shared.
"""
from __future__ import annotations

import hashlib
import logging
import re
import secrets
import uuid
from urllib.parse import urlencode, urlparse

from mysql.connector import IntegrityError

from flask import Blueprint, jsonify, redirect, request

from config import Config
from crm_sso import issue_crm_sso_token
from db import get_db_connection
from rate_limits import limiter as _limiter
from services.audit_service import close_safely, write_audit
from services import google_oidc
from session_security import issue_session, set_refresh_cookie, legacy_refresh_body_allowed

google_auth_bp = Blueprint("google_auth", __name__)
log = logging.getLogger(__name__)

PORTALS = ("admin", "employee")
ADMIN_ROLES = ("COMPANY_ADMIN", "HR_ADMIN", "PLATFORM_SUPER_ADMIN")
LOGIN_CODE_TTL_SECONDS = 60
_SLUG = re.compile(r"[a-z0-9][a-z0-9-]{0,189}")
RESERVED_SLUGS = {"digidara", "admin", "api", "www", "app", "login", "signup", "support", "help", "people", "system"}


def google_configured() -> bool:
    if not (Config.GOOGLE_OIDC_ENABLED and Config.GOOGLE_OIDC_CLIENT_ID
            and Config.GOOGLE_OIDC_CLIENT_SECRET and Config.GOOGLE_OIDC_REDIRECT_URI):
        return False
    parsed = urlparse(Config.GOOGLE_OIDC_REDIRECT_URI)
    return parsed.scheme == "https" or (parsed.scheme == "http" and parsed.hostname in ("localhost", "127.0.0.1"))


def _frontend_base() -> str:
    if Config.GOOGLE_OIDC_FRONTEND_URL:
        return Config.GOOGLE_OIDC_FRONTEND_URL.rstrip("/")
    parsed = urlparse(Config.GOOGLE_OIDC_REDIRECT_URI)
    return f"{parsed.scheme}://{parsed.netloc}"


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _no_store(response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


def _portal(value) -> str:
    value = str(value or "").strip().lower()
    return value if value in PORTALS else "admin"


def _error_redirect(portal: str, error: str):
    path = "/signup" if portal == "signup" else f"/{_portal(portal)}/login"
    return _no_store(redirect(f"{_frontend_base()}{path}?{urlencode({'auth_error': error})}"))


def signup_enabled() -> bool:
    return google_configured() and Config.GOOGLE_TENANT_SIGNUP_ENABLED


@google_auth_bp.after_request
def _headers(response):
    return _no_store(response)


@google_auth_bp.route("/auth/google/status", methods=["GET"])
def google_status():
    return jsonify({"enabled": google_configured(), "signup_enabled": signup_enabled()}), 200


@google_auth_bp.route("/auth/google/start", methods=["GET"])
@_limiter.limit("10 per minute")
def google_start():
    portal = _portal(request.args.get("portal"))
    if not google_configured():
        return _error_redirect(portal, "google_unavailable")
    slug = str(request.args.get("tenant_slug") or "").strip().lower()
    if slug and not _SLUG.fullmatch(slug):
        return _error_redirect(portal, "tenant_unavailable")

    state, nonce = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    conn = get_db_connection()
    if not conn:
        return _error_redirect(portal, "google_unavailable")
    cursor = None
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("DELETE FROM oauth_login_transactions WHERE expires_at <= UTC_TIMESTAMP()")
        cursor.execute(
            "INSERT INTO oauth_login_transactions (id, provider, state_hash, nonce, portal, tenant_slug, expires_at) "
            "VALUES (%s,'google',%s,%s,%s,%s, DATE_ADD(UTC_TIMESTAMP(), INTERVAL %s SECOND))",
            (str(uuid.uuid4()), _digest(state), nonce, portal, slug or None, Config.GOOGLE_OIDC_STATE_TTL_SECONDS),
        )
        conn.commit()
    except Exception:
        log.warning("google_start_failed")
        return _error_redirect(portal, "google_unavailable")
    finally:
        close_safely(cursor, conn)
    return _no_store(redirect(google_oidc.authorization_url(
        Config.GOOGLE_OIDC_CLIENT_ID, Config.GOOGLE_OIDC_REDIRECT_URI, state, nonce)))


def clean_company_name(value) -> str:
    name = re.sub(r"\s+", " ", str(value or "")).strip()
    if not 2 <= len(name) <= 120 or not re.search(r"[A-Za-z0-9]", name) or re.search(r"[<>{}\x00-\x1f]", name):
        return ""
    return name


@google_auth_bp.route("/auth/google/signup/start", methods=["GET"])
@_limiter.limit("5 per minute")
def google_signup_start():
    if not signup_enabled():
        return _error_redirect("signup", "signup_unavailable")
    company = clean_company_name(request.args.get("company"))
    if not company:
        return _error_redirect("signup", "company_name_invalid")
    state, nonce = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    conn = get_db_connection()
    if not conn:
        return _error_redirect("signup", "google_unavailable")
    cursor = None
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("DELETE FROM oauth_login_transactions WHERE expires_at <= UTC_TIMESTAMP()")
        cursor.execute(
            "INSERT INTO oauth_login_transactions (id, provider, state_hash, nonce, portal, tenant_slug, company_name, expires_at) "
            "VALUES (%s,'google',%s,%s,'signup',NULL,%s, DATE_ADD(UTC_TIMESTAMP(), INTERVAL %s SECOND))",
            (str(uuid.uuid4()), _digest(state), nonce, company, Config.GOOGLE_OIDC_STATE_TTL_SECONDS),
        )
        conn.commit()
    except Exception:
        log.warning("google_signup_start_failed")
        return _error_redirect("signup", "google_unavailable")
    finally:
        close_safely(cursor, conn)
    return _no_store(redirect(google_oidc.authorization_url(
        Config.GOOGLE_OIDC_CLIENT_ID, Config.GOOGLE_OIDC_REDIRECT_URI, state, nonce)))


def slug_candidates(company: str):
    base = re.sub(r"[^a-z0-9]+", "-", company.lower()).strip("-")[:60].strip("-") or "company"
    if base not in RESERVED_SLUGS:
        yield base
    for n in range(2, 50):
        yield f"{base}-{n}"
    while True:
        yield f"{base}-{secrets.token_hex(3)}"


class _SignupRefused(Exception):
    pass


def _create_company(cursor, company: str, email: str, subject: str, claims: dict):
    """Create the workspace and its owner; returns (user, membership, slug)."""
    cursor.execute("SELECT 1 FROM user_identities WHERE provider='google' AND issuer='https://accounts.google.com' AND provider_subject=%s LIMIT 1", (subject,))
    if cursor.fetchone():
        raise _SignupRefused("account_exists")
    cursor.execute("SELECT 1 FROM users WHERE LOWER(email)=%s LIMIT 1", (email,))
    if cursor.fetchone():
        raise _SignupRefused("account_exists")

    for slug in slug_candidates(company):
        cursor.execute("SELECT 1 FROM tenants WHERE slug=%s", (slug,))
        if not cursor.fetchone():
            break
    from services.plan_service import trial_values
    cursor.execute(
        "INSERT INTO tenants (name, slug, status, plan_code, subscription_status, current_period_end) "
        "VALUES (%s,%s,'ACTIVE',%s,%s,%s)",
        (company, slug, *trial_values()),
    )
    tenant_id = cursor.lastrowid

    given = str(claims.get("given_name") or "").strip()[:60]
    family = str(claims.get("family_name") or "").strip()[:60]
    if not given:
        given = (str(claims.get("name") or "").strip() or email.split("@")[0])[:60]
    cursor.execute("INSERT INTO departments (tenant_id, name, is_active) VALUES (%s,'Management',TRUE)", (tenant_id,))
    department_id = cursor.lastrowid
    cursor.execute(
        "INSERT INTO employees (tenant_id, first_name, last_name, email, designation, department, department_id, employee_number) "
        "VALUES (%s,%s,%s,%s,'Administrator','Management',%s,1)",
        (tenant_id, given, family, email, department_id),
    )
    employee_id = cursor.lastrowid
    username = re.sub(r"[^a-z0-9._-]", "", email.split("@")[0].lower())[:40] or "admin"
    from services.password_policy import hash_password  # local: keeps bcrypt out of module import
    cursor.execute(
        "INSERT INTO users (tenant_id, employee_id, username, email, password_hash, role, account_status) "
        "VALUES (%s,%s,%s,%s,%s,'Admin','Active')",
        # Random, never shown: the owner signs in with Google (or resets via Forgot Password).
        (tenant_id, employee_id, username, email, hash_password(secrets.token_urlsafe(24) + "Aa1!")),
    )
    user_id = cursor.lastrowid
    cursor.execute(
        "INSERT INTO tenant_memberships (tenant_id, user_id, employee_id, role, status) VALUES (%s,%s,%s,'COMPANY_ADMIN','ACTIVE')",
        (tenant_id, user_id, employee_id),
    )
    membership_id = cursor.lastrowid
    cursor.execute(
        "INSERT INTO user_identities (tenant_id, user_id, provider, issuer, provider_subject, provider_email, email_verified, last_login_at) "
        "VALUES (%s,%s,'google','https://accounts.google.com',%s,%s,1,UTC_TIMESTAMP())",
        (tenant_id, user_id, subject, email),
    )
    cursor.execute("INSERT INTO company_profile (tenant_id, company_name) VALUES (%s,%s)", (tenant_id, company))
    user = {"id": user_id, "tenant_id": tenant_id, "employee_id": employee_id, "username": username,
            "email": email, "account_status": "Active"}
    membership = {"id": membership_id, "role": "COMPANY_ADMIN", "tenant_id": tenant_id, "employee_id": employee_id}
    return user, membership, slug


def _consume_transaction(cursor, raw_state: str):
    """Mark the transaction used (before contacting Google) and return it, or None."""
    if not raw_state:
        return None
    cursor.execute(
        "SELECT id, nonce, portal, tenant_slug, expires_at > UTC_TIMESTAMP() AS live, consumed_at, company_name "
        "FROM oauth_login_transactions WHERE state_hash=%s AND provider='google' FOR UPDATE",
        (_digest(raw_state),),
    )
    row = cursor.fetchone()
    if not row or row["consumed_at"] is not None or not row["live"]:
        return None
    cursor.execute("UPDATE oauth_login_transactions SET consumed_at=UTC_TIMESTAMP() WHERE id=%s", (row["id"],))
    return row


def _find_user(cursor, email: str, subject: str, tenant_slug):
    """Return (user, error). Linked Google account first, then an invited user by verified email."""
    slug_sql, slug_args = ("AND t.slug=%s", [tenant_slug]) if tenant_slug else ("", [])
    cursor.execute(
        "SELECT u.*, ui.id AS identity_id FROM user_identities ui "
        "JOIN users u ON u.id=ui.user_id AND u.tenant_id=ui.tenant_id JOIN tenants t ON t.id=ui.tenant_id "
        "WHERE ui.provider='google' AND ui.issuer='https://accounts.google.com' AND ui.provider_subject=%s "
        + slug_sql + " FOR UPDATE",
        [subject] + slug_args,
    )
    linked = cursor.fetchall()
    if len(linked) == 1:
        user = linked[0]
        if str(user.get("email") or "").strip().lower() != email:
            return None, "google_identity_conflict"
        return user, None
    if len(linked) > 1:
        return None, "tenant_required"

    cursor.execute(
        "SELECT u.* FROM users u JOIN tenants t ON t.id=u.tenant_id "
        "WHERE LOWER(u.email)=%s AND t.status='ACTIVE' " + slug_sql + " FOR UPDATE",
        [email] + slug_args,
    )
    matches = cursor.fetchall()
    if not matches:
        return None, "google_account_not_invited"
    if len(matches) > 1:
        return None, "tenant_required"
    user = matches[0]
    cursor.execute(
        "SELECT provider_subject FROM user_identities WHERE tenant_id=%s AND user_id=%s AND provider='google'",
        (user["tenant_id"], user["id"]),
    )
    other = cursor.fetchone()
    if other and other["provider_subject"] != subject:
        return None, "google_identity_conflict"
    return user, None


def _active_membership(cursor, user_id):
    cursor.execute("""
        SELECT tm.id, tm.role, tm.tenant_id, tm.employee_id
        FROM tenant_memberships tm JOIN tenants t ON t.id=tm.tenant_id
        WHERE tm.user_id=%s AND tm.status='ACTIVE' AND t.status='ACTIVE'
        AND (tm.employee_id IS NULL OR EXISTS (SELECT 1 FROM employees e WHERE e.id=tm.employee_id AND e.tenant_id=tm.tenant_id AND e.status='Active'))
        ORDER BY tm.id ASC LIMIT 2
    """, (user_id,))
    rows = cursor.fetchall()
    return rows[0] if len(rows) == 1 else None


@google_auth_bp.route("/auth/google/callback", methods=["GET"])
def google_callback():
    conn = get_db_connection()
    if not conn:
        return _error_redirect("admin", "google_unavailable")
    cursor = None
    portal = "admin"
    try:
        cursor = conn.cursor(dictionary=True)
        transaction = _consume_transaction(cursor, str(request.args.get("state") or ""))
        conn.commit()  # consumption is durable even if the rest fails
        if not transaction:
            log.warning("google_login_rejected: invalid, expired or reused state")
            return _error_redirect("admin", "google_auth_failed")
        portal = transaction["portal"]

        if request.args.get("error"):
            return _error_redirect(portal, "google_cancelled" if request.args.get("error") == "access_denied" else "google_auth_failed")
        code = str(request.args.get("code") or "")
        if not code or not google_configured():
            return _error_redirect(portal, "google_unavailable" if not google_configured() else "google_auth_failed")

        try:
            encoded = google_oidc.exchange_code(Config.GOOGLE_OIDC_CLIENT_ID, Config.GOOGLE_OIDC_CLIENT_SECRET,
                                                Config.GOOGLE_OIDC_REDIRECT_URI, code)
            claims = google_oidc.verify_id_token(Config.GOOGLE_OIDC_CLIENT_ID, encoded, transaction["nonce"])
        except google_oidc.GoogleOidcError:
            log.warning("google_login_rejected: token validation failed")
            return _error_redirect(portal, "google_auth_failed")

        email = str(claims["email"]).strip().lower()
        subject = str(claims["sub"]).strip()
        if portal == "signup":
            if not signup_enabled():
                return _error_redirect("signup", "signup_unavailable")
            company = clean_company_name(transaction.get("company_name"))
            if not company:
                return _error_redirect("signup", "company_name_invalid")
            try:
                user, membership, slug = _create_company(cursor, company, email, subject, claims)
            except _SignupRefused as refused:
                conn.rollback()
                return _error_redirect("signup", str(refused))
            except IntegrityError:
                conn.rollback()
                log.warning("google_signup_conflict")
                return _error_redirect("signup", "account_exists")
            login_code = _issue_login_code(cursor, user, membership, "admin")
            write_audit("tenant.signup.google", "tenant", membership["tenant_id"], metadata={"slug": slug})
            conn.commit()
            log.info("google_signup_created tenant_id=%s", membership["tenant_id"])
            return _no_store(redirect(f"{_frontend_base()}/auth/google/complete#{urlencode({'code': login_code, 'portal': 'admin', 'new': '1'})}"))

        user, error = _find_user(cursor, email, subject, transaction.get("tenant_slug"))
        if error:
            write_audit("auth.google.denied", "session", result="FAILURE", metadata={"reason": error})
            conn.commit()
            return _error_redirect(portal, error)
        if user["account_status"] != "Active":
            return _error_redirect(portal, "account_inactive")
        membership = _active_membership(cursor, user["id"])
        if not membership:
            return _error_redirect(portal, "account_inactive")
        is_admin = membership["role"] in ADMIN_ROLES
        if (portal == "admin") != is_admin:
            return _error_redirect(portal, "wrong_portal")

        if not user.get("identity_id"):
            cursor.execute(
                "INSERT INTO user_identities (tenant_id, user_id, provider, issuer, provider_subject, provider_email, email_verified, last_login_at) "
                "VALUES (%s,%s,'google','https://accounts.google.com',%s,%s,1,UTC_TIMESTAMP())",
                (user["tenant_id"], user["id"], subject, email),
            )
        else:
            cursor.execute("UPDATE user_identities SET provider_email=%s, email_verified=1, last_login_at=UTC_TIMESTAMP() WHERE id=%s",
                           (email, user["identity_id"]))

        login_code = _issue_login_code(cursor, user, membership, portal)
        write_audit("auth.google.success", "session", metadata={"user_id": user["id"]})
        conn.commit()
        # Fragment, not query: never sent to any server or written to access logs.
        return _no_store(redirect(f"{_frontend_base()}/auth/google/complete#{urlencode({'code': login_code, 'portal': portal})}"))
    except Exception:
        log.exception("google_callback_unexpected_error")
        try:
            conn.rollback()
        except Exception:
            pass
        return _error_redirect(portal, "google_auth_failed")
    finally:
        close_safely(cursor, conn)


def _issue_login_code(cursor, user, membership, portal) -> str:
    login_code = secrets.token_urlsafe(32)
    cursor.execute("DELETE FROM oauth_login_codes WHERE expires_at <= UTC_TIMESTAMP()")
    cursor.execute(
        "INSERT INTO oauth_login_codes (code_hash, user_id, tenant_id, membership_id, portal, expires_at) "
        "VALUES (%s,%s,%s,%s,%s, DATE_ADD(UTC_TIMESTAMP(), INTERVAL %s SECOND))",
        (_digest(login_code), user["id"], membership["tenant_id"], membership["id"], portal, LOGIN_CODE_TTL_SECONDS),
    )
    return login_code


@google_auth_bp.route("/auth/google/exchange", methods=["POST"])
@_limiter.limit("20 per minute")
def google_exchange():
    data = request.get_json(silent=True) or {}
    raw = str(data.get("code") or "")
    if not raw or len(raw) > 200:
        return jsonify({"error": "Google sign-in expired. Please try again."}), 400
    conn = get_db_connection()
    if not conn:
        return jsonify({"error": "Database error"}), 500
    cursor = None
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT code_hash, user_id, tenant_id, membership_id, portal, expires_at > UTC_TIMESTAMP() AS live, consumed_at "
            "FROM oauth_login_codes WHERE code_hash=%s FOR UPDATE", (_digest(raw),))
        row = cursor.fetchone()
        if not row or row["consumed_at"] is not None or not row["live"]:
            conn.rollback()
            return jsonify({"error": "Google sign-in expired. Please try again."}), 400
        cursor.execute("UPDATE oauth_login_codes SET consumed_at=UTC_TIMESTAMP() WHERE code_hash=%s", (row["code_hash"],))

        cursor.execute("SELECT * FROM users WHERE id=%s AND tenant_id=%s FOR UPDATE", (row["user_id"], row["tenant_id"]))
        user = cursor.fetchone()
        membership = _active_membership(cursor, row["user_id"]) if user else None
        if not user or user["account_status"] != "Active" or not membership or membership["id"] != row["membership_id"]:
            conn.commit()
            return jsonify({"error": "This account is not active. Contact admin."}), 403

        payload, refresh_token = _session_payload(cursor, user, membership)
        conn.commit()
        return set_refresh_cookie(jsonify(payload), refresh_token), 200
    except Exception:
        log.exception("google_exchange_unexpected_error")
        try:
            conn.rollback()
        except Exception:
            pass
        return jsonify({"error": "Internal server error"}), 500
    finally:
        close_safely(cursor, conn)


def _session_payload(cursor, user, membership) -> tuple[dict, str]:
    """Same session and response shape as POST /api/login."""
    role = membership["role"]
    is_admin = role in ADMIN_ROLES
    tokens = issue_session(cursor, user, membership["id"])
    cursor.execute("UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE id = %s", (user["id"],))
    full_name, profile_picture, department, employee_number = user["username"], None, None, None
    if user.get("employee_id"):
        cursor.execute("SELECT first_name, last_name, profile_picture, department, employee_number FROM employees WHERE id = %s", (user["employee_id"],))
        emp = cursor.fetchone()
        if emp:
            profile_picture, department = emp.get("profile_picture"), emp.get("department")
            employee_number = emp.get("employee_number")
            if emp.get("first_name"):
                full_name = f"{emp['first_name']} {emp.get('last_name', '')}".strip()
    response_role = "Administrator" if is_admin else "Employee"
    payload = {
        "token": tokens["token"],
        "role": response_role,
        "role_key": role,
        "redirect": "/dashboard" if is_admin else "/employee/dashboard",
        "crm_sso_token": issue_crm_sso_token(user["email"], full_name, role),
        "user": {
            "id": user["id"], "employee_id": user["employee_id"], "employee_number": employee_number, "username": user["username"],
            "email": user["email"], "role": response_role, "role_key": role, "name": full_name,
            "profile_picture": profile_picture, "department": department,
            # This payload is issued only after the Google callback has linked
            # and verified the identity, so no additional database lookup is
            # necessary here.
            "has_google_identity": True,
            "has_people_password": bool(user.get('password_set_at')),
        },
    }
    if legacy_refresh_body_allowed():
        payload['refresh_token'] = tokens['refresh_token']
    return payload, tokens['refresh_token']
