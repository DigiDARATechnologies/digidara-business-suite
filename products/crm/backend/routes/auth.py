from datetime import datetime, timedelta, timezone
import hashlib
import hmac
from html import escape
import ipaddress
import re
import secrets
import uuid
import time
from urllib.parse import urlencode, urlparse

import jwt
from flask import Blueprint, current_app, jsonify, redirect, request
from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_jwt,
    get_jwt_identity,
    jwt_required,
    set_access_cookies,
    set_refresh_cookies,
    unset_jwt_cookies,
)
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from extensions import db
from models import (
    AccountToken,
    AuthRateLimit,
    AuthSession,
    CompanySettings,
    Integration,
    LoginOtpChallenge,
    OAuthLoginTransaction,
    OAuthSignupTransaction,
    Role,
    Tenant,
    User,
    UserIdentity,
    WhatsAppTemplateTrigger,
)
from permissions import permission_role, serialize_permissions
from services.email_service import send_email
from services.account_email_service import configured as account_email_configured, send_account_email
from services.whatsapp_service import send_whatsapp_template
from services.integration_service import integration_config
from services.super_admin_service import is_super_admin
from services.tenant_welcome_service import send_first_login_welcome
from services.google_oidc import (
    GoogleOidcError,
    authorization_url as google_authorization_url,
    exchange_code as google_exchange_code,
    verify_id_token as google_verify_id_token,
)
from models.user import PASSWORD_HASHER
from schemas import ChangePasswordRequest, LoginRequest, ResendOtpRequest, SignupRequest, VerifyOtpRequest
from security import validate_json
from services.password_policy import password_policy_error
from .utils import current_tenant_id, current_user, login_required, validate_profile_image

bp = Blueprint("auth", __name__, url_prefix="/api/auth")
# Verified against unknown logins so response time does not reveal whether an
# account exists (Argon2 verification dominates the request time).
_DUMMY_PASSWORD_HASH = PASSWORD_HASHER.hash(secrets.token_urlsafe(16))


def burn_password_check(password):
    try:
        PASSWORD_HASHER.verify(_DUMMY_PASSWORD_HASH, str(password or ""))
    except Exception:
        pass
    return False
SIGNUP_CONSENT_VERSION = "2026-09-29"
EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def google_oidc_configured():
    required = (
        current_app.config.get("GOOGLE_OIDC_CLIENT_ID"),
        current_app.config.get("GOOGLE_OIDC_CLIENT_SECRET"),
        current_app.config.get("GOOGLE_OIDC_REDIRECT_URI"),
    )
    if not current_app.config.get("GOOGLE_OIDC_ENABLED") or not all(required):
        return False
    redirect_uri = urlparse(current_app.config["GOOGLE_OIDC_REDIRECT_URI"])
    return redirect_uri.scheme == "https" or (
        redirect_uri.scheme == "http" and redirect_uri.hostname in {"localhost", "127.0.0.1"}
    )


def safe_return_path(value):
    value = str(value or "/dashboard").strip()
    parsed = urlparse(value)
    if not value.startswith("/") or value.startswith("//") or "\\" in value or parsed.scheme or parsed.netloc:
        return "/dashboard"
    return value if value.startswith("/dashboard") else "/dashboard"


def frontend_auth_url(tenant_slug=None, error=None, return_path=None):
    base = current_app.config["CRM_FRONTEND_URL"].rstrip("/")
    safe_slug = tenant_slug if re.fullmatch(r"[a-z0-9][a-z0-9-]{0,189}", str(tenant_slug or "")) else None
    path = f"/t/{safe_slug}/login" if safe_slug else "/login"
    query = {}
    if error:
        query["auth_error"] = error
    if return_path and safe_return_path(return_path) != "/dashboard":
        query["return_to"] = safe_return_path(return_path)
    return f"{base}{path}" + (f"?{urlencode(query)}" if query else "")


def frontend_signup_url(error=None):
    base = current_app.config["CRM_FRONTEND_URL"].rstrip("/")
    return f"{base}/signup" + (f"?{urlencode({'auth_error': error})}" if error else "")


def state_digest(state):
    return hashlib.sha256(state.encode("utf-8")).hexdigest()


def no_store_redirect(location):
    response = redirect(location)
    response.headers["Cache-Control"] = "no-store"
    return response


def valid_google_claims(claims, nonce):
    expires_at = claims.get("exp")
    return not (
        claims.get("aud") != current_app.config["GOOGLE_OIDC_CLIENT_ID"]
        or str(claims.get("iss") or "") not in {"https://accounts.google.com", "accounts.google.com"}
        or not isinstance(expires_at, (int, float))
        or expires_at <= datetime.now(timezone.utc).timestamp()
        or not hmac.compare_digest(str(claims.get("nonce") or ""), nonce)
        or claims.get("email_verified") is not True
        or not str(claims.get("sub") or "").strip()
        or not str(claims.get("email") or "").strip()
    )


def organization_name(value):
    return re.sub(r"\s+", " ", str(value or "").strip())


def google_profile_picture(value):
    """Accept only the HTTPS Google-hosted photo URL from a verified ID token."""
    picture = str(value or "").strip()
    if not picture or len(picture) > 2048:
        return None
    parsed = urlparse(picture)
    hostname = str(parsed.hostname or "").lower()
    if parsed.scheme != "https" or not (
        hostname == "googleusercontent.com" or hostname.endswith(".googleusercontent.com")
    ):
        return None
    return picture


def sync_google_profile(user, claims):
    """Use profile fields Google signed, without replacing a user-uploaded photo."""
    display_name = organization_name(claims.get("name"))
    if user.signup_method == "google" and display_name:
        user.name = display_name[:150]
        user.avatar_initials = "".join(part[0] for part in display_name.split()[:2]).upper() or "A"
    picture = google_profile_picture(claims.get("picture"))
    current_picture = str(user.avatar_url or "").strip()
    if picture and (not current_picture or google_profile_picture(current_picture)):
        user.avatar_url = picture


def normalized_signup_phone(value):
    raw = str(value or "").strip()
    digits = phone_digits(raw)
    if len(digits) < 10 or len(digits) > 15:
        return None
    return f"+{digits}" if raw.startswith("+") else digits


def tenant_slug(name):
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:170] or "workspace"
    return f"{base}-{secrets.token_hex(4)}"


def google_error_redirect(transaction, error):
    tenant = db.session.get(Tenant, transaction.tenant_id) if transaction and transaction.tenant_id else None
    return no_store_redirect(frontend_auth_url(tenant.slug if tenant else None, error))


def client_ip():
    raw_ip = request.remote_addr or "unknown"
    proxy_hops = max(0, int(current_app.config.get("AUTH_LOGIN_PROXY_HOPS") or 0))
    if proxy_hops:
        forwarded = [item.strip() for item in request.headers.get("X-Forwarded-For", "").split(",") if item.strip()]
        if len(forwarded) >= proxy_hops:
            raw_ip = forwarded[-proxy_hops]

    try:
        parsed = ipaddress.ip_address(raw_ip)
        if getattr(parsed, "ipv4_mapped", None):
            parsed = parsed.ipv4_mapped
        return parsed.compressed
    except ValueError:
        return "unknown"


def rate_limit_value(config_key, default):
    match = re.match(r"\s*(\d+)", str(current_app.config.get(config_key) or default))
    return max(1, int(match.group(1))) if match else default


def rate_bucket_hash(scope, value, window_id):
    signing_key = current_app.config["SECRET_KEY"].encode("utf-8")
    raw = f"{scope}:{value}:{window_id}".encode("utf-8")
    return hmac.new(signing_key, raw, hashlib.sha256).hexdigest()


def increment_rate_bucket(scope, value, window_id, expires_at, now):
    bucket_hash = rate_bucket_hash(scope, value, window_id)
    values = {
        "bucket_hash": bucket_hash,
        "scope": scope,
        "attempts": 1,
        "expires_at": expires_at,
        "updated_at": now,
    }
    dialect = db.session.get_bind().dialect.name
    if dialect == "mysql":
        statement = mysql_insert(AuthRateLimit).values(**values)
        statement = statement.on_duplicate_key_update(
            attempts=AuthRateLimit.attempts + 1,
            updated_at=now,
        )
    elif dialect == "sqlite":
        statement = sqlite_insert(AuthRateLimit).values(**values)
        statement = statement.on_conflict_do_update(
            index_elements=[AuthRateLimit.bucket_hash],
            set_={"attempts": AuthRateLimit.attempts + 1, "updated_at": now},
        )
    else:
        row = db.session.get(AuthRateLimit, bucket_hash)
        if row:
            row.attempts += 1
            row.updated_at = now
            return row
        row = AuthRateLimit(**values)
        db.session.add(row)
        db.session.flush()
        return row

    db.session.execute(statement)
    db.session.flush()
    return db.session.get(AuthRateLimit, bucket_hash, populate_existing=True)


def consume_login_rate_limit(login):
    if current_app.config.get("TESTING"):
        return 0

    window_seconds = max(10, int(current_app.config.get("AUTH_LOGIN_RATE_WINDOW_SECONDS") or 60))
    now_epoch = time.time()
    window_id = int(now_epoch // window_seconds)
    expires_epoch = (window_id + 1) * window_seconds
    now = datetime.fromtimestamp(now_epoch, timezone.utc).replace(tzinfo=None)
    expires_at = datetime.fromtimestamp(expires_epoch, timezone.utc).replace(tzinfo=None)
    address = client_ip()
    normalized_login = (login or "").strip().lower()
    buckets = [
        ("pair", f"{address}:{normalized_login}", rate_limit_value("AUTH_LOGIN_RATE_LIMIT", 5)),
        ("account", normalized_login, rate_limit_value("AUTH_LOGIN_ACCOUNT_RATE_LIMIT", 5)),
        ("ip", address, rate_limit_value("AUTH_LOGIN_IP_RATE_LIMIT", 30)),
    ]

    limited = False
    for scope, value, limit in buckets:
        row = increment_rate_bucket(scope, value, window_id, expires_at, now)
        limited = limited or row.attempts > limit

    AuthRateLimit.query.filter(AuthRateLimit.expires_at <= now).delete(synchronize_session=False)
    db.session.commit()
    return max(1, int(expires_epoch - now_epoch)) if limited else 0


def consume_google_start_rate_limit(tenant_slug):
    if current_app.config.get("TESTING"):
        return 0
    window_seconds = max(10, int(current_app.config.get("AUTH_LOGIN_RATE_WINDOW_SECONDS") or 60))
    now_epoch = time.time()
    window_id = int(now_epoch // window_seconds)
    expires_epoch = (window_id + 1) * window_seconds
    now = datetime.fromtimestamp(now_epoch, timezone.utc).replace(tzinfo=None)
    expires_at = datetime.fromtimestamp(expires_epoch, timezone.utc).replace(tzinfo=None)
    address = client_ip()
    buckets = (
        ("google_pair", f"{address}:{tenant_slug}", rate_limit_value("AUTH_GOOGLE_START_RATE_LIMIT", 10)),
        ("google_ip", address, rate_limit_value("AUTH_LOGIN_IP_RATE_LIMIT", 30)),
    )
    limited = False
    for scope, value, limit in buckets:
        row = increment_rate_bucket(scope, value, window_id, expires_at, now)
        limited = limited or row.attempts > limit
    AuthRateLimit.query.filter(AuthRateLimit.expires_at <= now).delete(synchronize_session=False)
    db.session.commit()
    return max(1, int(expires_epoch - now_epoch)) if limited else 0


def consume_signup_rate_limit(email):
    if current_app.config.get("TESTING"):
        return 0
    window_seconds = max(10, int(current_app.config.get("AUTH_LOGIN_RATE_WINDOW_SECONDS") or 60))
    now_epoch = time.time()
    window_id = int(now_epoch // window_seconds)
    expires_epoch = (window_id + 1) * window_seconds
    now = datetime.fromtimestamp(now_epoch, timezone.utc).replace(tzinfo=None)
    expires_at = datetime.fromtimestamp(expires_epoch, timezone.utc).replace(tzinfo=None)
    address = client_ip()
    buckets = (
        ("signup_pair", f"{address}:{email}", rate_limit_value("AUTH_SIGNUP_RATE_LIMIT", 5)),
        ("signup_ip", address, rate_limit_value("AUTH_LOGIN_IP_RATE_LIMIT", 30)),
    )
    limited = False
    for scope, value, limit in buckets:
        row = increment_rate_bucket(scope, value, window_id, expires_at, now)
        limited = limited or row.attempts > limit
    AuthRateLimit.query.filter(AuthRateLimit.expires_at <= now).delete(synchronize_session=False)
    db.session.commit()
    return max(1, int(expires_epoch - now_epoch)) if limited else 0


def auth_user(user):
    data = user.to_dict()
    tenant = db.session.get(Tenant, user.tenant_id)
    company = CompanySettings.query.filter_by(tenant_id=user.tenant_id).first()
    has_tely = Integration.query.filter_by(tenant_id=user.tenant_id, type="tely", is_active=True).first() is not None
    data["tenant"] = {
        "id": tenant.id,
        "slug": tenant.slug,
        "name": company.company_name if company and company.company_name else tenant.name,
        "logo_url": company.logo_url if company else None,
        "website": company.website if company else None,
        "products": {
            "tely": has_tely,
            # Server-side IVR calling (Tely rings staff, then the lead).
            "tely_direct": has_tely and bool(current_app.config.get("TELY_API_KEY")),
        },
    } if tenant else None
    data["permission_role"] = permission_role(user.role, user.tenant_id)
    role = Role.query.filter_by(tenant_id=user.tenant_id, key=data["permission_role"]).first()
    data["role_label"] = role.label if role else ("Administrator" if data["permission_role"] == "admin" else "Staff")
    data["permissions"] = serialize_permissions(user.role, user.tenant_id)
    data["is_super_admin"] = is_super_admin(user)
    return data


def phone_digits(value):
    digits = re.sub(r"\D+", "", str(value or ""))
    if digits.startswith("00"):
        digits = digits[2:]
    return digits


def whatsapp_recipient(phone):
    digits = phone_digits(phone)
    if len(digits) == 10:
        return f"91{digits}"
    return digits


def masked_phone(phone):
    digits = phone_digits(phone)
    return f"******{digits[-4:]}" if len(digits) >= 4 else "your registered number"


def masked_email(email):
    local, separator, domain = str(email or "").strip().partition("@")
    if not separator or not local or not domain:
        return "your registered email address"
    visible = local[:1]
    return f"{visible}{'*' * max(3, min(8, len(local) - 1))}@{domain}"


def otp_digest(challenge_id, otp):
    # Derive a purpose-specific key so OTP digests and Flask session signing do
    # not use the same key material directly. The challenge ID prevents the
    # same OTP from producing the same digest across login attempts.
    root_key = current_app.config["SECRET_KEY"].encode("utf-8")
    otp_key = hmac.new(root_key, b"crm-login-otp-v1", hashlib.sha256).digest()
    return hmac.new(otp_key, f"{challenge_id}:{otp}".encode("utf-8"), hashlib.sha256).hexdigest()


def new_otp():
    return f"{secrets.randbelow(1_000_000):06d}"


def otp_response(challenge):
    wait_seconds = max(0, current_app.config["LOGIN_OTP_RESEND_SECONDS"] - int((datetime.utcnow() - challenge.last_sent_at).total_seconds()))
    channel = challenge.delivery_channel or "whatsapp"
    destination_hint = challenge.recipient_hint or (
        masked_email(challenge.user.email) if channel == "email" else masked_phone(challenge.user.phone)
    )
    return {
        "otp_required": True,
        "challenge_id": challenge.id,
        "delivery_channel": channel,
        "destination_hint": destination_hint,
        # Kept for older frontend clients while they migrate to destination_hint.
        "phone_hint": masked_phone(challenge.user.phone),
        "expires_in": max(0, int((challenge.expires_at - datetime.utcnow()).total_seconds())),
        "resend_in": wait_seconds,
    }


def send_login_otp_email(challenge, otp):
    if not challenge.user.email or not EMAIL_PATTERN.fullmatch(challenge.user.email):
        return {"ok": False, "skipped": True, "error": "No valid email address is registered."}
    ttl_minutes = max(1, int(current_app.config["LOGIN_OTP_TTL_SECONDS"] / 60))
    subject = "Your DigiDARA AI Powered CRM login code"
    html = (
        f"<p>Hello {escape(challenge.user.name or 'there')},</p>"
        f"<p>Your DigiDARA AI Powered CRM login code is <strong>{escape(otp)}</strong>.</p>"
        f"<p>This code expires in {ttl_minutes} minute{'s' if ttl_minutes != 1 else ''}. "
        "If you did not try to sign in, you can ignore this email.</p>"
    )
    result = send_email(
        challenge.user.email,
        subject,
        html,
        tenant_id=challenge.tenant_id,
    )
    # Login codes may use the explicitly configured platform account sender;
    # customer communication must never borrow another workspace's inbox.
    if result.get("skipped") and account_email_configured():
        try:
            send_account_email(challenge.user.email, subject,
                               f"Your DigiDARA CRM login code is {otp}. It expires in {ttl_minutes} minutes.", html)
            result = {"ok": True}
        except Exception:
            result = {"ok": False, "error": "Could not send the login email. Please try again later."}
    return {
        **result,
        "delivery_channel": "email",
        "recipient_hint": masked_email(challenge.user.email),
    }


def send_login_otp(challenge, otp):
    # Staff accounts use email first. This avoids depending on an approved
    # WhatsApp authentication template for routine employee access.
    email_first = challenge.user.role != "admin"
    email_result = send_login_otp_email(challenge, otp) if email_first else None
    if email_result and email_result.get("ok"):
        return email_result

    whatsapp = integration_config("whatsapp", tenant_id=challenge.tenant_id)
    trigger = WhatsAppTemplateTrigger.query.filter_by(tenant_id=challenge.tenant_id, event_key="login_otp", enabled=True).first()
    approved = trigger.template if trigger and trigger.template and trigger.template.status == "APPROVED" and trigger.template.category == "AUTHENTICATION" else None
    template_name = approved.name if approved else whatsapp.get("login_otp_template") or current_app.config["WHATSAPP_LOGIN_OTP_TEMPLATE_NAME"]
    language = approved.language if approved else whatsapp.get("template_language") or current_app.config.get("WHATSAPP_TEMPLATE_LANGUAGE", "en")
    url_button_enabled = whatsapp.get(
        "login_otp_url_button",
        current_app.config.get("WHATSAPP_LOGIN_OTP_URL_BUTTON_ENABLED", True),
    )
    if isinstance(url_button_enabled, str):
        url_button_enabled = url_button_enabled.strip().lower() in {"1", "true", "yes", "on"}
    kwargs = {"tenant_id": challenge.tenant_id} if approved else {}
    recipient_phone = whatsapp_recipient(challenge.user.phone)
    result = send_whatsapp_template(
        recipient_phone,
        template_name,
        language,
        [otp],
        [otp] if url_button_enabled else None,
        **kwargs,
    ) if recipient_phone else {
        "ok": False,
        "skipped": True,
        "error": "No registered phone number is available.",
    }
    if result.get("ok"):
        return {
            **result,
            "delivery_channel": "whatsapp",
            "recipient_hint": masked_phone(challenge.user.phone),
        }

    # Administrators still prefer WhatsApp, but any synchronous provider
    # failure now falls back to Gmail instead of ending the login attempt.
    if email_result is None:
        email_result = send_login_otp_email(challenge, otp)
    if email_result.get("ok"):
        return email_result
    return {
        **email_result,
        "error": (
            f"Gmail: {email_result.get('error') or 'delivery failed'}; "
            f"WhatsApp: {result.get('error') or 'delivery failed'}"
        ),
    }


def meta_message_id(result):
    messages = (result.get("data") or {}).get("messages") or []
    return str(messages[0].get("id") or "")[:190] if messages else None


def issue_tokens(user, auth_session=None):
    now = datetime.utcnow()
    if auth_session is None:
        AuthSession.query.filter(AuthSession.expires_at <= now).delete(synchronize_session=False)
        auth_session = AuthSession(
            id=str(uuid.uuid4()),
            user_id=user.id,
            refresh_jti=str(uuid.uuid4()),
            expires_at=now,
            last_refreshed_at=now,
        )
        db.session.add(auth_session)
        user.last_login = now
        if user.role != "admin":
            from services.notification_service import notify_admins
            notify_admins(
                user.tenant_id,
                "staff_login",
                "Staff signed in",
                f"{user.name} signed in to the CRM.",
            )

    claims = {
        "session_policy": current_app.config["JWT_SESSION_POLICY"],
        "sid": auth_session.id,
    }
    access_token = create_access_token(identity=str(user.id), additional_claims=claims)
    refresh_token = create_refresh_token(identity=str(user.id), additional_claims=claims)
    refresh_claims = decode_token(refresh_token)
    auth_session.refresh_jti = refresh_claims["jti"]
    auth_session.expires_at = datetime.fromtimestamp(refresh_claims["exp"], timezone.utc).replace(tzinfo=None)
    auth_session.last_refreshed_at = now
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "user": auth_user(user),
        "session": auth_session,
    }


def authenticated_response(tokens, include_user=True):
    payload = {"authenticated": True}
    if include_user:
        payload["user"] = tokens["user"]
    response = jsonify(payload)
    set_access_cookies(response, tokens["access_token"])
    set_refresh_cookies(response, tokens["refresh_token"])
    response.headers["Cache-Control"] = "no-store"
    return response


@bp.get("/google/status")
def google_status():
    slug = str(request.args.get("tenant_slug") or "").strip().lower()
    tenant = Tenant.query.filter_by(slug=slug, status="active").first() if slug else None
    return jsonify({
        "enabled": bool(google_oidc_configured() and (tenant if slug else True)),
        "tenant": {"slug": tenant.slug, "name": tenant.name} if tenant else None,
    })


@bp.get("/google/signup/status")
def google_signup_status():
    return jsonify({
        "enabled": bool(current_app.config.get("CRM_SELF_SERVICE_SIGNUP_ENABLED", True) and current_app.config.get("GOOGLE_TENANT_SIGNUP_ENABLED") and google_oidc_configured()),
    })


@bp.post("/google/signup/start")
def google_signup_start():
    if not current_app.config.get("CRM_SELF_SERVICE_SIGNUP_ENABLED", True) or not current_app.config.get("GOOGLE_TENANT_SIGNUP_ENABLED") or not google_oidc_configured():
        return jsonify({"message": "Google workspace signup is not available."}), 503

    data = request.get_json(silent=True) or {}
    name = organization_name(data.get("organization_name"))
    if len(name) < 2 or len(name) > 150:
        return jsonify({"message": "Company name must be between 2 and 150 characters."}), 400
    if data.get("accepted_terms") is not True:
        return jsonify({"message": "Accept the Terms of Service and Privacy Policy to continue."}), 400

    retry_after = consume_google_start_rate_limit("tenant-signup")
    if retry_after:
        response = jsonify({"message": "Too many signup attempts. Please wait and try again."})
        response.status_code = 429
        response.headers["Retry-After"] = str(retry_after)
        return response

    now = datetime.utcnow()
    OAuthSignupTransaction.query.filter(
        OAuthSignupTransaction.expires_at <= now
    ).delete(synchronize_session=False)
    state = secrets.token_urlsafe(32)
    transaction = OAuthSignupTransaction(
        id=str(uuid.uuid4()),
        provider="google",
        state_hash=state_digest(state),
        nonce=secrets.token_urlsafe(32),
        organization_name=name,
        consent_version=SIGNUP_CONSENT_VERSION,
        consent_accepted_at=now,
        expires_at=now + timedelta(seconds=current_app.config["GOOGLE_OIDC_STATE_TTL_SECONDS"]),
    )
    db.session.add(transaction)
    db.session.commit()
    response = jsonify({"authorization_url": google_authorization_url(current_app.config, state, transaction.nonce)})
    response.headers["Cache-Control"] = "no-store"
    return response


@bp.get("/google/start")
def google_start():
    slug = str(request.args.get("tenant_slug") or "").strip().lower()
    tenant = Tenant.query.filter_by(slug=slug).first() if slug else None
    if not google_oidc_configured():
        return no_store_redirect(frontend_auth_url(slug or None, "google_unavailable"))
    if slug and (not tenant or tenant.status != "active"):
        return no_store_redirect(frontend_auth_url(slug or None, "tenant_unavailable"))

    retry_after = consume_google_start_rate_limit(slug or "account-discovery")
    if retry_after:
        return no_store_redirect(frontend_auth_url(slug, "too_many_attempts"))

    now = datetime.utcnow()
    OAuthLoginTransaction.query.filter(
        OAuthLoginTransaction.expires_at <= now
    ).delete(synchronize_session=False)
    state = secrets.token_urlsafe(32)
    transaction = OAuthLoginTransaction(
        id=str(uuid.uuid4()),
        tenant_id=tenant.id if tenant else None,
        provider="google",
        state_hash=state_digest(state),
        nonce=secrets.token_urlsafe(32),
        return_path=safe_return_path(request.args.get("return_to")),
        expires_at=now + timedelta(seconds=current_app.config["GOOGLE_OIDC_STATE_TTL_SECONDS"]),
    )
    db.session.add(transaction)
    db.session.commit()
    return no_store_redirect(google_authorization_url(current_app.config, state, transaction.nonce))


def complete_google_signup(transaction, now):
    transaction.consumed_at = now
    db.session.commit()

    if request.args.get("error"):
        error = "google_cancelled" if request.args.get("error") == "access_denied" else "google_auth_failed"
        return no_store_redirect(frontend_signup_url(error))
    code = str(request.args.get("code") or "")
    if not code or not current_app.config.get("CRM_SELF_SERVICE_SIGNUP_ENABLED", True) or not current_app.config.get("GOOGLE_TENANT_SIGNUP_ENABLED") or not google_oidc_configured():
        return no_store_redirect(frontend_signup_url("google_unavailable"))

    try:
        encoded_id_token = google_exchange_code(current_app.config, code)
        claims = google_verify_id_token(current_app.config, encoded_id_token)
    except GoogleOidcError as exc:
        current_app.logger.warning("Google tenant signup rejected: provider token validation failed: %s", exc)
        return no_store_redirect(frontend_signup_url("google_auth_failed"))

    if not valid_google_claims(claims, transaction.nonce):
        current_app.logger.warning("Google tenant signup rejected: required identity claim validation failed")
        return no_store_redirect(frontend_signup_url("google_auth_failed"))

    email = str(claims["email"]).strip().lower()
    display_name = organization_name(claims.get("name")) or email.split("@", 1)[0]
    subject = str(claims["sub"])
    if User.query.filter_by(email=email).first() or UserIdentity.query.filter_by(
        provider="google", issuer="https://accounts.google.com", provider_subject=subject
    ).first():
        current_app.logger.info("Google tenant signup rejected: account already exists")
        return no_store_redirect(frontend_signup_url("account_already_exists"))
    slug = tenant_slug(transaction.organization_name)
    while Tenant.query.filter_by(slug=slug).first():
        slug = tenant_slug(transaction.organization_name)

    tenant = Tenant(name=transaction.organization_name, slug=slug, status="active")
    from services.plan_service import apply_verified_company_exemption, start_trial
    start_trial(tenant)
    apply_verified_company_exemption(tenant, email, verified=True, is_admin=True)
    db.session.add(tenant)
    db.session.flush()
    from services.tenant_role_service import ensure_system_roles
    ensure_system_roles(tenant.id)
    user = User(
        tenant_id=tenant.id,
        name=display_name[:150],
        email=email,
        role="admin",
        is_primary_admin=True,
        is_active=1,
        otp_enabled=0,
        signup_method="google",
        email_verified_at=now,
        terms_accepted_at=transaction.consent_accepted_at,
        privacy_accepted_at=transaction.consent_accepted_at,
        consent_version=transaction.consent_version,
        avatar_initials="".join(part[0] for part in display_name.split()[:2]).upper() or "A",
        avatar_url=google_profile_picture(claims.get("picture")),
    )
    user.set_password(secrets.token_urlsafe(32))
    db.session.add(user)
    db.session.flush()
    db.session.add(UserIdentity(
        tenant_id=tenant.id,
        user_id=user.id,
        provider="google",
        issuer="https://accounts.google.com",
        provider_subject=subject,
        provider_email=email,
        email_verified=1,
        last_login_at=now,
    ))
    from services.lead_customization_service import fresh_config
    import json
    db.session.add(CompanySettings(
        tenant_id=tenant.id,
        company_name=tenant.name,
        email=email,
        website="",
        city="",
        google_review_url="",
        course_name_options="",
        internship_name_options="",
        business_service_options="",
        lead_customization_json=json.dumps(fresh_config()),
    ))
    try:
        payload = issue_tokens(user)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        current_app.logger.warning("Google tenant signup rejected: concurrent identity conflict")
        return no_store_redirect(frontend_signup_url("google_signup_conflict"))

    send_first_login_welcome(user)
    current_app.logger.info("Google tenant signup succeeded tenant_id=%s user_id=%s", tenant.id, user.id)
    response = redirect(f"{current_app.config['CRM_FRONTEND_URL'].rstrip('/')}/dashboard")
    set_access_cookies(response, payload["access_token"])
    set_refresh_cookies(response, payload["refresh_token"])
    response.headers["Cache-Control"] = "no-store"
    return response


@bp.post("/signup")
@validate_json(SignupRequest)
def email_signup():
    if not current_app.config.get("CRM_SELF_SERVICE_SIGNUP_ENABLED", True):
        return jsonify({"message": "Workspace signup is not open yet. Please contact support."}), 503
    data = request.get_json(silent=True) or {}
    company_name = organization_name(data.get("organization_name"))
    full_name = organization_name(data.get("full_name"))
    email = str(data.get("email") or "").strip().lower()
    phone = normalized_signup_phone(data.get("phone"))
    password = str(data.get("password") or "")
    password_confirmation = str(data.get("password_confirmation") or "")

    if len(company_name) < 2 or len(company_name) > 150:
        return jsonify({"message": "Company name must be between 2 and 150 characters."}), 400
    if len(full_name) < 2 or len(full_name) > 150:
        return jsonify({"message": "Full name must be between 2 and 150 characters."}), 400
    if len(email) > 190 or not EMAIL_PATTERN.fullmatch(email):
        return jsonify({"message": "Enter a valid email address."}), 400
    if not phone:
        return jsonify({"message": "Enter a valid mobile number with 10 to 15 digits."}), 400
    policy_error = password_policy_error(password, email=email, name=full_name)
    if policy_error:
        return jsonify({"message": policy_error, "code": "weak_password"}), 400
    if password != password_confirmation:
        return jsonify({"message": "Passwords do not match."}), 400
    if data.get("accepted_terms") is not True:
        return jsonify({"message": "Accept the Terms of Service and Privacy Policy to continue."}), 400

    retry_after = consume_signup_rate_limit(email)
    if retry_after:
        response = jsonify({"message": "Too many signup attempts. Please wait and try again."})
        response.status_code = 429
        response.headers["Retry-After"] = str(retry_after)
        return response

    if User.query.filter_by(email=email).first():
        return jsonify({"message": "An account already exists for this email. Sign in instead or ask your administrator to change your role."}), 409

    now = datetime.utcnow()
    slug = tenant_slug(company_name)
    while Tenant.query.filter_by(slug=slug).first():
        slug = tenant_slug(company_name)

    tenant = Tenant(name=company_name, slug=slug, status="active")
    from services.plan_service import start_trial
    start_trial(tenant)
    db.session.add(tenant)
    db.session.flush()
    from services.tenant_role_service import ensure_system_roles
    ensure_system_roles(tenant.id)
    user = User(
        tenant_id=tenant.id,
        name=full_name,
        login_id=email.split("@", 1)[0][:80],
        email=email,
        phone=phone,
        role="admin",
        is_primary_admin=True,
        is_active=1,
        otp_enabled=1,
        signup_method="email",
        email_verification_required=True,
        terms_accepted_at=now,
        privacy_accepted_at=now,
        consent_version=SIGNUP_CONSENT_VERSION,
        avatar_initials="".join(part[0] for part in full_name.split()[:2]).upper() or "A",
    )
    user.set_password(password)
    db.session.add(user)
    from services.lead_customization_service import fresh_config
    import json
    db.session.add(CompanySettings(
        tenant_id=tenant.id,
        company_name=company_name,
        email=email,
        phone=phone,
        website="",
        city="",
        google_review_url="",
        course_name_options="",
        internship_name_options="",
        business_service_options="",
        lead_customization_json=json.dumps(fresh_config()),
    ))
    try:
        db.session.flush()
        payload = issue_tokens(user)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"message": "An account already exists for this email. Sign in instead or ask your administrator to change your role."}), 409

    from routes.account import notify
    notify(user, "verify", 1440)
    current_app.logger.info("Email tenant signup succeeded tenant_id=%s user_id=%s", tenant.id, user.id)
    response = authenticated_response(payload)
    response.status_code = 201
    return response


@bp.get("/google/callback")
def google_callback():
    raw_state = str(request.args.get("state") or "")
    transaction = (
        OAuthLoginTransaction.query
        .filter_by(state_hash=state_digest(raw_state), provider="google")
        .with_for_update()
        .first()
        if raw_state else None
    )
    now = datetime.utcnow()
    if not transaction and raw_state:
        signup_transaction = (
            OAuthSignupTransaction.query
            .filter_by(state_hash=state_digest(raw_state), provider="google")
            .with_for_update()
            .first()
        )
        if signup_transaction:
            if signup_transaction.consumed_at or signup_transaction.expires_at <= now:
                return no_store_redirect(frontend_signup_url("google_auth_failed"))
            return complete_google_signup(signup_transaction, now)
    if not transaction or transaction.consumed_at or transaction.expires_at <= now:
        current_app.logger.warning("Google login rejected: invalid, expired, or reused state")
        return no_store_redirect(frontend_auth_url(error="google_auth_failed"))

    # Consume before contacting Google. A callback can never be replayed, even
    # if the provider exchange fails or two requests arrive concurrently.
    transaction.consumed_at = now
    db.session.commit()

    if request.args.get("error"):
        error = "google_cancelled" if request.args.get("error") == "access_denied" else "google_auth_failed"
        return google_error_redirect(transaction, error)
    code = str(request.args.get("code") or "")
    if not code or not google_oidc_configured():
        return google_error_redirect(transaction, "google_unavailable" if not google_oidc_configured() else "google_auth_failed")

    try:
        encoded_id_token = google_exchange_code(current_app.config, code)
        claims = google_verify_id_token(current_app.config, encoded_id_token)
    except GoogleOidcError as exc:
        current_app.logger.warning("Google login rejected: provider token validation failed: %s", exc)
        return google_error_redirect(transaction, "google_auth_failed")

    if not valid_google_claims(claims, transaction.nonce):
        current_app.logger.warning("Google login rejected: required identity claim validation failed")
        return google_error_redirect(transaction, "google_auth_failed")

    issuer = "https://accounts.google.com"
    subject = str(claims["sub"])
    email = str(claims.get("email") or "").strip().lower()
    if not email:
        return google_error_redirect(transaction, "google_auth_failed")

    # Tenant-specific URLs remain supported, but the normal login flow is
    # identity-first: Google identifies the person and CRM discovers their
    # company without asking them to remember a workspace code.
    if transaction.tenant_id:
        tenant = db.session.get(Tenant, transaction.tenant_id)
        identities = UserIdentity.query.filter_by(
            tenant_id=transaction.tenant_id,
            provider="google",
            issuer=issuer,
            provider_subject=subject,
        ).with_for_update().all()
        email_users = User.query.filter_by(tenant_id=transaction.tenant_id, email=email).with_for_update().all()
    else:
        identities = UserIdentity.query.filter_by(
            provider="google",
            issuer=issuer,
            provider_subject=subject,
        ).with_for_update().limit(2).all()
        if len(identities) > 1:
            current_app.logger.info("Google login needs company selection: subject has multiple memberships")
            return google_error_redirect(transaction, "google_account_ambiguous")
        tenant = db.session.get(Tenant, identities[0].tenant_id) if identities else None
        email_users = [] if identities else (
            User.query
            .join(Tenant, Tenant.id == User.tenant_id)
            .filter(Tenant.status == "active", User.email == email)
            .with_for_update()
            .limit(2)
            .all()
        )
        if not identities and len(email_users) > 1:
            current_app.logger.info("Google login needs company selection: email has multiple memberships")
            return google_error_redirect(transaction, "google_account_ambiguous")
        if not identities and email_users:
            tenant = db.session.get(Tenant, email_users[0].tenant_id)

    if not tenant or tenant.status != "active":
        current_app.logger.warning("Google login denied: inactive or unresolved tenant id=%s", transaction.tenant_id)
        error = "google_account_not_invited" if not tenant else "tenant_unavailable"
        return google_error_redirect(transaction, error)

    identity = identities[0] if identities else None
    email_user = email_users[0] if email_users else User.query.filter_by(
        tenant_id=tenant.id, email=email
    ).with_for_update().first()

    if identity:
        user = db.session.get(User, identity.user_id)
        if not user or user.tenant_id != tenant.id or (email_user and email_user.id != user.id):
            current_app.logger.warning("Google login denied: identity conflict tenant_id=%s", tenant.id)
            return google_error_redirect(transaction, "google_identity_conflict")
    else:
        user = email_user
        if not user:
            current_app.logger.info("Google login denied: account not invited tenant_id=%s", tenant.id)
            return google_error_redirect(transaction, "google_account_not_invited")
        existing_provider = UserIdentity.query.filter_by(
            tenant_id=tenant.id, user_id=user.id, provider="google"
        ).first()
        if existing_provider:
            current_app.logger.warning("Google login denied: provider conflict tenant_id=%s user_id=%s", tenant.id, user.id)
            return google_error_redirect(transaction, "google_identity_conflict")
        identity = UserIdentity(
            tenant_id=tenant.id,
            user_id=user.id,
            provider="google",
            issuer=issuer,
            provider_subject=subject,
            provider_email=email,
            email_verified=1,
        )
        db.session.add(identity)

    if not user.is_active:
        current_app.logger.info("Google login denied: inactive user tenant_id=%s user_id=%s", tenant.id, user.id)
        return google_error_redirect(transaction, "account_inactive")

    sync_google_profile(user, claims)
    # A Google-verified address is sufficient verification for the matching
    # manual CRM account. Without clearing this flag, identity linking succeeds
    # but the user is immediately sent back to /account/verify after login.
    if str(user.email or "").strip().lower() == email:
        user.email_verified_at = user.email_verified_at or now
        user.email_verification_required = False
        AccountToken.query.filter_by(
            tenant_id=user.tenant_id, user_id=user.id, purpose="verify", consumed_at=None
        ).update({"consumed_at": now}, synchronize_session=False)
        from services.plan_service import apply_verified_company_exemption
        apply_verified_company_exemption(
            tenant, email, verified=True,
            is_admin=user.role == "admin" and user.signup_method != "invite",
        )
    identity.provider_email = email
    identity.email_verified = 1
    identity.last_login_at = now
    try:
        payload = issue_tokens(user)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        current_app.logger.warning("Google login denied: concurrent identity conflict tenant_id=%s", tenant.id)
        return google_error_redirect(transaction, "google_identity_conflict")

    send_first_login_welcome(user)
    current_app.logger.info("Google login succeeded tenant_id=%s user_id=%s", tenant.id, user.id)
    response = redirect(f"{current_app.config['CRM_FRONTEND_URL'].rstrip('/')}{transaction.return_path}")
    set_access_cookies(response, payload["access_token"])
    set_refresh_cookies(response, payload["refresh_token"])
    response.headers["Cache-Control"] = "no-store"
    return response


@bp.post("/login")
@validate_json(LoginRequest)
def login():
    data = request.get_json() or {}
    login_type = str(data.get("login_type") or "").strip().lower()
    if login_type not in {"admin", "staff"}:
        return jsonify({"message": "Select Admin Login or Staff Login."}), 400
    login = data.get("email", "").strip().lower()
    tenant_slug = str(data.get("tenant_slug") or "").strip().lower()
    retry_after = consume_login_rate_limit(f"{tenant_slug}:{login}" if tenant_slug else login)
    if retry_after:
        response = jsonify({"message": "Too many login attempts. Please wait and try again."})
        response.status_code = 429
        response.headers["Retry-After"] = str(retry_after)
        return response
    if tenant_slug:
        tenant = Tenant.query.filter_by(slug=tenant_slug, status="active").first()
        if not tenant:
            return jsonify({"message": "Select a valid company workspace."}), 400
        user = (
            User.query
            .filter(User.tenant_id == tenant.id, or_(User.email == login, User.login_id == login))
            .with_for_update()
            .first()
        )
    else:
        # Legacy API clients may omit the workspace only when the identifier is
        # unambiguous. The browser login always supplies a tenant slug.
        matches = (
            User.query
            .join(Tenant, Tenant.id == User.tenant_id)
            .filter(Tenant.status == "active", or_(User.email == login, User.login_id == login))
            .limit(2)
            .all()
        )
        if len(matches) > 1:
            return jsonify({"message": "Enter your company workspace to continue."}), 400
        user = matches[0] if matches else None
    if (
        (not user and burn_password_check(data.get("password", "")))
        or not user
        or not user.check_password(data.get("password", ""))
        or not user.is_active
    ):
        return jsonify({"message": "Invalid credentials"}), 401

    if user.email_verification_required and not user.email_verified_at:
        return jsonify({"message": "Verify your email before signing in.", "code": "email_verification_required"}), 403

    is_admin = user.role == "admin"
    if login_type == "admin" and not is_admin:
        return jsonify({"message": "This is a staff account. Please use Staff Login."}), 403
    if login_type == "staff" and is_admin:
        return jsonify({"message": "This is an administrator account. Please use Admin Login."}), 403

    if not user.otp_enabled:
        payload = issue_tokens(user)
        db.session.commit()
        send_first_login_welcome(user)
        return authenticated_response(payload)

    if not phone_digits(user.phone) and not EMAIL_PATTERN.fullmatch(str(user.email or "")):
        return jsonify({"message": "No registered phone number or email address is available for this account. Contact your administrator."}), 409

    now = datetime.utcnow()
    latest = LoginOtpChallenge.query.filter_by(user_id=user.id, consumed_at=None).order_by(LoginOtpChallenge.created_at.desc()).first()
    if latest:
        staff_needs_email_challenge = user.role != "admin" and latest.delivery_channel != "email"
        if latest.expires_at > now and not staff_needs_email_challenge:
            # Re-entering valid credentials must not create another challenge,
            # reset the guess budget, or silently send another paid message.
            db.session.commit()  # persist a legacy-hash -> Argon2id upgrade
            return jsonify(otp_response(latest)), 202
        latest.consumed_at = now
    challenge = LoginOtpChallenge(
        id=str(uuid.uuid4()),
        user_id=user.id,
        otp_hash="pending",
        expires_at=now + timedelta(seconds=current_app.config["LOGIN_OTP_TTL_SECONDS"]),
        attempts=0,
        max_attempts=current_app.config["LOGIN_OTP_MAX_ATTEMPTS"],
        last_sent_at=now,
        send_attempts=1,
        delivery_status="sending",
        delivery_channel="whatsapp",
        tenant_id=user.tenant_id,
    )
    otp = new_otp()
    challenge.otp_hash = otp_digest(challenge.id, otp)
    db.session.add(challenge)
    db.session.commit()

    result = send_login_otp(challenge, otp)
    challenge.delivery_channel = result.get("delivery_channel") or "whatsapp"
    challenge.recipient_hint = result.get("recipient_hint")
    if not result.get("ok"):
        challenge.delivery_status = "failed"
        challenge.consumed_at = datetime.utcnow()
        db.session.commit()
        current_app.logger.error("Login OTP delivery failed for user %s: %s", user.id, result.get("error") or result.get("data"))
        return jsonify({"message": "We could not send the login OTP. Configure WhatsApp or Gmail in Settings and try again."}), 503

    challenge.delivery_status = "sent"
    challenge.meta_message_id = meta_message_id(result)
    db.session.commit()
    return jsonify(otp_response(challenge)), 202


@bp.post("/sso")
def sso_login():
    """Shared login: accept a short-lived token minted by People right
    after a real login there, and recognize the same person here without
    asking them to log in a second time. See
    products/people/backend/crm_sso.py::issue_crm_sso_token for the
    sending side.

    Deliberately bypasses OTP -- People already verified this person with
    a real password; requiring CRM's own OTP on top would defeat the point
    of "shared login," and an SSO-provisioned user has no phone number on
    file to send one to anyway.
    """
    if not current_app.config["PEOPLE_CRM_SSO_SECRET"]:
        return jsonify({"message": "Shared login is not configured."}), 503

    token = (request.get_json(silent=True) or {}).get("token", "")
    try:
        claims = jwt.decode(
            token,
            current_app.config["PEOPLE_CRM_SSO_SECRET"],
            algorithms=["HS256"],
            audience="crm",
        )
    except jwt.PyJWTError:
        return jsonify({"message": "Invalid or expired shared-login token."}), 401
    if claims.get("iss") != "people":
        return jsonify({"message": "Invalid or expired shared-login token."}), 401

    email = str(claims.get("email") or "").strip().lower()
    if not email:
        return jsonify({"message": "Invalid or expired shared-login token."}), 401

    tenant_id = current_tenant_id()
    user = User.query.filter(User.tenant_id == tenant_id, User.email == email).with_for_update().first()
    if user is None:
        # First time this person has ever reached CRM via shared login --
        # provision an account rather than reject them. Admin-shaped People
        # roles map to CRM's own "admin"; everything else to "employee",
        # matching the User model's own default for a plain signup.
        # People's raw tenant_memberships.role values (see products/people/
        # backend/migrations/versions/001_phase1_saas_foundation.py) --
        # not its display-string "Administrator"/"Employee".
        people_role = str(claims.get("role") or "").strip().upper()
        crm_role = "admin" if people_role in {"PLATFORM_SUPER_ADMIN", "COMPANY_ADMIN", "HR_ADMIN"} else "employee"
        user = User(
            name=claims.get("name") or email,
            email=email,
            role=crm_role,
            is_active=1,
            otp_enabled=0,  # no phone on file for an SSO-only account
            tenant_id=current_tenant_id(),
        )
        user.set_password(secrets.token_urlsafe(32))  # never used -- SSO only
        db.session.add(user)
        db.session.flush()
    elif not user.is_active:
        return jsonify({"message": "This account has been suspended. Contact admin."}), 403

    payload = issue_tokens(user)
    db.session.commit()
    return authenticated_response(payload)


@bp.post("/verify-otp")
@validate_json(VerifyOtpRequest)
def verify_otp():
    data = request.get_json() or {}
    challenge_id = str(data.get("challenge_id") or "").strip()
    otp = str(data.get("otp") or "")
    challenge = LoginOtpChallenge.query.filter_by(id=challenge_id).with_for_update().first() if challenge_id else None
    now = datetime.utcnow()

    if not challenge or challenge.consumed_at or not challenge.user or not challenge.user.is_active:
        return jsonify({"message": "This OTP request is no longer valid. Please sign in again."}), 401
    if challenge.expires_at <= now:
        challenge.consumed_at = now
        db.session.commit()
        return jsonify({"message": "The OTP has expired. Please sign in again."}), 401
    if challenge.attempts >= challenge.max_attempts:
        challenge.consumed_at = now
        db.session.commit()
        return jsonify({"message": "Too many incorrect attempts. Please sign in again."}), 429

    challenge.attempts += 1
    if not re.fullmatch(r"[0-9]{6}", otp) or not hmac.compare_digest(challenge.otp_hash, otp_digest(challenge.id, otp)):
        remaining = challenge.max_attempts - challenge.attempts
        if remaining <= 0:
            challenge.consumed_at = now
        db.session.commit()
        return jsonify({
            "message": "Incorrect OTP. Please sign in again." if remaining <= 0 else f"Incorrect OTP. {remaining} attempt{'s' if remaining != 1 else ''} remaining."
        }), 401

    challenge.consumed_at = now
    payload = issue_tokens(challenge.user)
    db.session.commit()
    send_first_login_welcome(challenge.user)
    return authenticated_response(payload)


@bp.post("/resend-otp")
@validate_json(ResendOtpRequest)
def resend_otp():
    data = request.get_json() or {}
    challenge_id = str(data.get("challenge_id") or "").strip()
    challenge = LoginOtpChallenge.query.filter_by(id=challenge_id).with_for_update().first() if challenge_id else None
    now = datetime.utcnow()
    if not challenge or challenge.consumed_at or not challenge.user or not challenge.user.is_active or challenge.expires_at <= now:
        return jsonify({"message": "This OTP request is no longer valid. Please sign in again."}), 401

    if challenge.send_attempts >= current_app.config["LOGIN_OTP_MAX_SENDS"]:
        return jsonify({"message": "The OTP resend limit has been reached. Please sign in again after this request expires."}), 429

    wait_seconds = current_app.config["LOGIN_OTP_RESEND_SECONDS"] - int((now - challenge.last_sent_at).total_seconds())
    if wait_seconds > 0:
        return jsonify({"message": f"Please wait {wait_seconds} seconds before requesting another OTP.", **otp_response(challenge)}), 429

    otp = new_otp()
    challenge.otp_hash = otp_digest(challenge.id, otp)
    challenge.expires_at = now + timedelta(seconds=current_app.config["LOGIN_OTP_TTL_SECONDS"])
    challenge.last_sent_at = now
    challenge.send_attempts += 1
    challenge.delivery_status = "sending"
    db.session.commit()

    result = send_login_otp(challenge, otp)
    challenge.delivery_channel = result.get("delivery_channel") or challenge.delivery_channel or "whatsapp"
    challenge.recipient_hint = result.get("recipient_hint") or challenge.recipient_hint
    if not result.get("ok"):
        challenge.delivery_status = "failed"
        db.session.commit()
        current_app.logger.error("Login OTP resend failed for user %s: %s", challenge.user_id, result.get("error") or result.get("data"))
        return jsonify({"message": "We could not resend the login OTP. Configure WhatsApp or Gmail in Settings and try again."}), 503
    challenge.delivery_status = "sent"
    challenge.meta_message_id = meta_message_id(result)
    db.session.commit()
    return jsonify({"message": "A new OTP was sent.", **otp_response(challenge)})


@bp.post("/logout")
@jwt_required(refresh=True)
def logout():
    session_id = str(get_jwt().get("sid") or "")
    auth_session = AuthSession.query.filter_by(id=session_id).with_for_update().first() if session_id else None
    if auth_session and auth_session.revoked_at is None:
        auth_session.revoked_at = datetime.utcnow()
        auth_session.revoke_reason = "logout"
        db.session.commit()
    response = jsonify({"message": "Logged out"})
    unset_jwt_cookies(response)
    response.headers["Cache-Control"] = "no-store"
    return response


@bp.get("/me")
@login_required
def me():
    return jsonify(auth_user(current_user()))


@bp.put("/profile-photo")
@login_required
def update_profile_photo():
    data = request.get_json() or {}
    try:
        avatar_url = validate_profile_image(data.get("avatar_url"))
    except ValueError as error:
        return jsonify({"message": str(error)}), 400
    user = current_user()
    user.avatar_url = avatar_url
    db.session.commit()
    return jsonify(auth_user(user))


@bp.post("/change-password")
@login_required
@validate_json(ChangePasswordRequest)
def change_password():
    data = request.get_json() or {}
    user = current_user()
    if not user.check_password(data.get("current_password", "")):
        return jsonify({"message": "Current password is incorrect"}), 400
    new_password = str(data.get("new_password") or "")
    policy_error = password_policy_error(new_password, email=user.email, login_id=user.login_id, name=user.name)
    if policy_error:
        return jsonify({"message": policy_error, "code": "weak_password"}), 400
    confirmation = data.get("new_password_confirmation")
    if confirmation is not None and new_password != str(confirmation):
        return jsonify({"message": "New passwords do not match"}), 400
    if new_password == str(data.get("current_password") or ""):
        return jsonify({"message": "Choose a new password that is different from your current one."}), 400
    user.set_password(new_password)
    # Other signed-in devices must re-authenticate after a password change.
    current_sid = str((get_jwt() or {}).get("sid") or "")
    revoke_other = AuthSession.query.filter(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
    if current_sid:
        revoke_other = revoke_other.filter(AuthSession.id != current_sid)
    revoke_other.update({"revoked_at": datetime.utcnow(), "revoke_reason": "password_changed"}, synchronize_session=False)
    db.session.commit()
    return jsonify({"message": "Password updated successfully"})


@bp.post("/refresh")
@jwt_required(refresh=True)
def refresh():
    user = db.session.get(User, int(get_jwt_identity()))
    if not user or not user.is_active:
        return jsonify({"message": "This session is no longer active. Please sign in again."}), 401
    if get_jwt().get("session_policy") != current_app.config["JWT_SESSION_POLICY"]:
        return jsonify({"message": "This session has expired under the updated security policy. Please sign in again."}), 401
    session_id = str(get_jwt().get("sid") or "")
    auth_session = AuthSession.query.filter_by(id=session_id).with_for_update().first() if session_id else None
    if (
        not auth_session
        or auth_session.revoked_at is not None
        or auth_session.refresh_jti != get_jwt().get("jti")
    ):
        return jsonify({"message": "This session is no longer active. Please sign in again."}), 401

    # Rotate both cookies and the stored refresh JTI. Replaying the previous
    # refresh token is rejected by the blocklist callback.
    tokens = issue_tokens(user, auth_session=auth_session)
    db.session.commit()
    return authenticated_response(tokens, include_user=False)
