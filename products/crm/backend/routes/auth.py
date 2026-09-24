from datetime import datetime, timedelta
import hashlib
import hmac
import re
import secrets
import uuid
import time
from collections import defaultdict, deque
from threading import Lock

import jwt
from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import create_access_token, create_refresh_token, get_jwt, get_jwt_identity, jwt_required
from sqlalchemy import or_
from extensions import db
from models import LoginOtpChallenge, Role, Tenant, User
from permissions import permission_role, serialize_permissions
from services.whatsapp_service import send_whatsapp_template
from services.integration_service import integration_config
from .utils import current_tenant_id, current_user, login_required

bp = Blueprint("auth", __name__, url_prefix="/api/auth")
_login_attempts = defaultdict(deque)
_login_attempts_lock = Lock()


def login_rate_key(login):
    return (id(current_app._get_current_object()), request.remote_addr or "unknown", login)


def login_rate_limited(login):
    if current_app.config.get("TESTING"):
        return False
    match = re.match(r"\s*(\d+)", str(current_app.config.get("AUTH_LOGIN_RATE_LIMIT") or "5"))
    limit = max(1, int(match.group(1))) if match else 5
    cutoff = time.monotonic() - 60
    key = login_rate_key(login)
    with _login_attempts_lock:
        attempts = _login_attempts[key]
        while attempts and attempts[0] < cutoff:
            attempts.popleft()
        return len(attempts) >= limit


def record_failed_login(login):
    with _login_attempts_lock:
        _login_attempts[login_rate_key(login)].append(time.monotonic())


def auth_user(user):
    data = user.to_dict()
    data["permission_role"] = permission_role(user.role, user.tenant_id)
    role = Role.query.filter_by(tenant_id=user.tenant_id, key=data["permission_role"]).first()
    data["role_label"] = role.label if role else ("Administrator" if data["permission_role"] == "admin" else "Staff")
    data["permissions"] = serialize_permissions(user.role, user.tenant_id)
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


def otp_digest(challenge_id, otp):
    key = current_app.config["SECRET_KEY"].encode("utf-8")
    return hmac.new(key, f"{challenge_id}:{otp}".encode("utf-8"), hashlib.sha256).hexdigest()


def new_otp():
    return f"{secrets.randbelow(1_000_000):06d}"


def otp_response(challenge):
    wait_seconds = max(0, current_app.config["LOGIN_OTP_RESEND_SECONDS"] - int((datetime.utcnow() - challenge.last_sent_at).total_seconds()))
    return {
        "otp_required": True,
        "challenge_id": challenge.id,
        "phone_hint": masked_phone(challenge.user.phone),
        "expires_in": max(0, int((challenge.expires_at - datetime.utcnow()).total_seconds())),
        "resend_in": wait_seconds,
    }


def send_login_otp(challenge, otp):
    whatsapp = integration_config("whatsapp")
    template_name = whatsapp.get("login_otp_template") or current_app.config["WHATSAPP_LOGIN_OTP_TEMPLATE_NAME"]
    language = whatsapp.get("template_language") or current_app.config.get("WHATSAPP_TEMPLATE_LANGUAGE", "en")
    url_button_enabled = whatsapp.get(
        "login_otp_url_button",
        current_app.config.get("WHATSAPP_LOGIN_OTP_URL_BUTTON_ENABLED", True),
    )
    if isinstance(url_button_enabled, str):
        url_button_enabled = url_button_enabled.strip().lower() in {"1", "true", "yes", "on"}
    return send_whatsapp_template(
        whatsapp_recipient(challenge.user.phone),
        template_name,
        language,
        [otp],
        [otp] if url_button_enabled else None,
    )


def meta_message_id(result):
    messages = (result.get("data") or {}).get("messages") or []
    return str(messages[0].get("id") or "")[:190] if messages else None


def issue_tokens(user):
    user.last_login = datetime.utcnow()
    claims = {"session_policy": current_app.config["JWT_SESSION_POLICY"]}
    return {
        "access_token": create_access_token(identity=str(user.id), additional_claims=claims),
        "refresh_token": create_refresh_token(identity=str(user.id), additional_claims=claims),
        "user": auth_user(user),
    }


def resolve_login_user(login, password, tenant_slug=None, login_type=None):
    """Find the one user this sign-in means.

    Emails and login ids are unique per tenant, not globally, so the same
    address can exist in several workspaces. Only accounts whose password
    matches are considered: if exactly one does, that is the user; if several
    do, the caller must say which workspace (`tenant` = slug) and gets the
    list to choose from. Returns (user, None), (None, None) for bad
    credentials, or (None, [workspace, ...]) when a choice is needed.
    """
    query = (
        User.query.join(Tenant, Tenant.id == User.tenant_id)
        .filter(or_(User.email == login, User.login_id == login), Tenant.status == "active")
    )
    slug = str(tenant_slug or "").strip().lower()
    if slug:
        query = query.filter(Tenant.slug == slug)
    matches = [user for user in query.order_by(User.id).all() if user.is_active and user.check_password(password)]
    if not matches:
        return None, None
    # Admin Login / Staff Login narrows the choice: the same person may be an
    # admin in one workspace and staff in another. When nothing fits the chosen
    # portal keep the matches so the caller can say "use the other login".
    matches = [user for user in matches if (user.role == "admin") == (login_type == "admin")] or matches
    if len(matches) > 1:
        tenants = {tenant.id: tenant for tenant in Tenant.query.filter(Tenant.id.in_({user.tenant_id for user in matches})).all()}
        return None, [{"slug": tenants[user.tenant_id].slug, "name": tenants[user.tenant_id].name} for user in matches]
    # Re-select with a row lock: the OTP challenge below must not race.
    return User.query.filter_by(id=matches[0].id).with_for_update().first(), None


@bp.post("/login")
def login():
    data = request.get_json() or {}
    login_type = str(data.get("login_type") or "").strip().lower()
    if login_type not in {"admin", "staff"}:
        return jsonify({"message": "Select Admin Login or Staff Login."}), 400
    login = data.get("email", "").strip().lower()
    if login_rate_limited(login):
        return jsonify({"message": "Too many login attempts. Please wait one minute and try again."}), 429
    user, workspaces = resolve_login_user(login, data.get("password", ""), data.get("tenant"), login_type)
    if workspaces:
        # Same email and password exist in more than one workspace. Only
        # revealed after the password matched, so this leaks nothing to
        # someone who does not already hold valid credentials.
        return jsonify({
            "code": "workspace_required",
            "message": "This account belongs to more than one workspace. Choose one to continue.",
            "workspaces": workspaces,
        }), 409
    if user is None:
        record_failed_login(login)
        return jsonify({"message": "Invalid credentials"}), 401

    is_admin = user.role == "admin"
    if login_type == "admin" and not is_admin:
        return jsonify({"message": "This is a staff account. Please use Staff Login."}), 403
    if login_type == "staff" and is_admin:
        return jsonify({"message": "This is an administrator account. Please use Admin Login."}), 403

    if not user.otp_enabled:
        payload = issue_tokens(user)
        db.session.commit()
        return jsonify(payload)

    if not phone_digits(user.phone):
        return jsonify({"message": "No registered phone number is available for this account. Contact your administrator."}), 409

    now = datetime.utcnow()
    latest = LoginOtpChallenge.query.filter_by(user_id=user.id, consumed_at=None).order_by(LoginOtpChallenge.created_at.desc()).first()
    resend_seconds = current_app.config["LOGIN_OTP_RESEND_SECONDS"]
    if latest and (now - latest.last_sent_at).total_seconds() < resend_seconds:
        return jsonify(otp_response(latest)), 202

    if latest:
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
        tenant_id=user.tenant_id,
    )
    otp = new_otp()
    challenge.otp_hash = otp_digest(challenge.id, otp)
    db.session.add(challenge)
    db.session.commit()

    result = send_login_otp(challenge, otp)
    if not result.get("ok"):
        challenge.delivery_status = "failed"
        challenge.consumed_at = datetime.utcnow()
        db.session.commit()
        current_app.logger.error("Login OTP delivery failed for user %s: %s", user.id, result.get("error") or result.get("data"))
        return jsonify({"message": "We could not send the login OTP. Check the WhatsApp integration and try again."}), 503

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

    user = User.query.filter(User.email == email).with_for_update().first()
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
    return jsonify(payload)


@bp.post("/verify-otp")
def verify_otp():
    data = request.get_json() or {}
    challenge_id = str(data.get("challenge_id") or "").strip()
    otp = re.sub(r"\D+", "", str(data.get("otp") or ""))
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
    if len(otp) != 6 or not hmac.compare_digest(challenge.otp_hash, otp_digest(challenge.id, otp)):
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
    return jsonify(payload)


@bp.post("/resend-otp")
def resend_otp():
    data = request.get_json() or {}
    challenge_id = str(data.get("challenge_id") or "").strip()
    challenge = LoginOtpChallenge.query.filter_by(id=challenge_id).with_for_update().first() if challenge_id else None
    now = datetime.utcnow()
    if not challenge or challenge.consumed_at or not challenge.user or not challenge.user.is_active or challenge.expires_at <= now:
        return jsonify({"message": "This OTP request is no longer valid. Please sign in again."}), 401

    wait_seconds = current_app.config["LOGIN_OTP_RESEND_SECONDS"] - int((now - challenge.last_sent_at).total_seconds())
    if wait_seconds > 0:
        return jsonify({"message": f"Please wait {wait_seconds} seconds before requesting another OTP.", **otp_response(challenge)}), 429

    otp = new_otp()
    challenge.otp_hash = otp_digest(challenge.id, otp)
    challenge.attempts = 0
    challenge.expires_at = now + timedelta(seconds=current_app.config["LOGIN_OTP_TTL_SECONDS"])
    challenge.last_sent_at = now
    challenge.send_attempts += 1
    challenge.delivery_status = "sending"
    db.session.commit()

    result = send_login_otp(challenge, otp)
    if not result.get("ok"):
        challenge.delivery_status = "failed"
        db.session.commit()
        current_app.logger.error("Login OTP resend failed for user %s: %s", challenge.user_id, result.get("error") or result.get("data"))
        return jsonify({"message": "We could not resend the login OTP. Check the WhatsApp integration and try again."}), 503
    challenge.delivery_status = "sent"
    challenge.meta_message_id = meta_message_id(result)
    db.session.commit()
    return jsonify({"message": "A new OTP was sent.", **otp_response(challenge)})


@bp.post("/logout")
@login_required
def logout():
    return jsonify({"message": "Logged out"})


@bp.get("/me")
@login_required
def me():
    return jsonify(auth_user(current_user()))


@bp.post("/change-password")
@login_required
def change_password():
    data = request.get_json() or {}
    user = current_user()
    if not user.check_password(data.get("current_password", "")):
        return jsonify({"message": "Current password is incorrect"}), 400
    user.set_password(data.get("new_password", ""))
    db.session.commit()
    return jsonify({"message": "Password changed"})


@bp.post("/refresh")
@jwt_required(refresh=True)
def refresh():
    user = db.session.get(User, int(get_jwt_identity()))
    if not user or not user.is_active:
        return jsonify({"message": "This session is no longer active. Please sign in again."}), 401
    if get_jwt().get("session_policy") != current_app.config["JWT_SESSION_POLICY"]:
        return jsonify({"message": "This session has expired under the updated security policy. Please sign in again."}), 401
    # Rotate both tokens. Each successful renewal extends the session for an
    # active user without weakening the short lifetime of access tokens.
    claims = {"session_policy": current_app.config["JWT_SESSION_POLICY"]}
    return jsonify({
        "access_token": create_access_token(identity=str(user.id), additional_claims=claims),
        "refresh_token": create_refresh_token(identity=str(user.id), additional_claims=claims),
    })
