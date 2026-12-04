import datetime
import json
import logging
import os
import jwt
from flask import Blueprint, jsonify, request, g

from config import Config
from db import get_db_connection
from rate_limits import limiter as _limiter
from services.audit_service import write_audit, close_safely
from services.crypto_service import crypto_service
from services.mfa_service import (
    generate_mfa_secret,
    get_totp_uri,
    generate_qr_code_data_uri,
    verify_totp,
    generate_recovery_codes,
    verify_and_consume_recovery_code,
)
from session_security import issue_session, set_refresh_cookie
from crm_sso import issue_crm_sso_token
import secrets
import threading
import time

logger = logging.getLogger(__name__)

mfa_bp = Blueprint('mfa', __name__)

_consumed_tokens_lock = threading.Lock()
_consumed_jtis: dict[str, float] = {}
_consumed_otps: dict[str, float] = {}


def _is_jti_consumed(jti: str) -> bool:
    if not jti:
        return False
    now = time.time()
    with _consumed_tokens_lock:
        expired = [k for k, exp in _consumed_jtis.items() if exp < now]
        for k in expired:
            del _consumed_jtis[k]
        return jti in _consumed_jtis


def _consume_jti(jti: str, expire_at: float):
    if not jti:
        return
    with _consumed_tokens_lock:
        _consumed_jtis[jti] = expire_at


def _is_otp_replayed(user_id: int, time_step: int) -> bool:
    now = time.time()
    key = f"{user_id}:{time_step}"
    with _consumed_tokens_lock:
        expired = [k for k, exp in _consumed_otps.items() if exp < now]
        for k in expired:
            del _consumed_otps[k]
        return key in _consumed_otps


def _record_used_otp(user_id: int, time_step: int):
    key = f"{user_id}:{time_step}"
    with _consumed_tokens_lock:
        _consumed_otps[key] = time.time() + 120


def issue_mfa_challenge_token(user_id: int, membership_id: int, purpose: str = "mfa_challenge") -> str:
    now = datetime.datetime.now(datetime.timezone.utc)
    jti = secrets.token_hex(16)
    return jwt.encode(
        {
            "user_id": user_id,
            "membership_id": membership_id,
            "purpose": purpose,
            "jti": jti,
            "iat": now,
            "exp": now + datetime.timedelta(minutes=5)
        },
        Config.JWT_SECRET,
        algorithm="HS256"
    )


def issue_step_up_token(user_id: int) -> str:
    now = datetime.datetime.now(datetime.timezone.utc)
    ttl_minutes = max(1, int(os.environ.get("STEP_UP_MFA_MINUTES", "10")))
    return jwt.encode(
        {
            "user_id": user_id,
            "purpose": "step_up_mfa",
            "jti": secrets.token_hex(16),
            "iat": now,
            "exp": now + datetime.timedelta(minutes=ttl_minutes),
        },
        Config.JWT_SECRET,
        algorithm="HS256",
    )


def require_step_up_mfa(func):
    """Require a fresh X-Step-Up-Token (issued within STEP_UP_MFA_MINUTES) when MFA is enabled or STEP_UP_MFA_REQUIRED=true."""
    from functools import wraps

    @wraps(func)
    def wrapped(*args, **kwargs):
        required = os.environ.get("STEP_UP_MFA_REQUIRED", "false").strip().lower() in ("1", "true", "yes")
        token = request.headers.get("X-Step-Up-Token", "").strip()
        if not token:
            if not required:
                return func(*args, **kwargs)
            return jsonify({"success": False, "code": "STEP_UP_MFA_REQUIRED", "message": "Fresh MFA verification required."}), 403
        try:
            claims = jwt.decode(token, Config.JWT_SECRET, algorithms=["HS256"])
            if claims.get("purpose") != "step_up_mfa" or str(claims.get("user_id")) != str(getattr(g, "user_id", "")):
                return jsonify({"success": False, "code": "STEP_UP_MFA_INVALID", "message": "Invalid step-up MFA token."}), 403
        except Exception:
            return jsonify({"success": False, "code": "STEP_UP_MFA_EXPIRED", "message": "Step-up MFA verification expired."}), 403
        return func(*args, **kwargs)

    return wrapped


def decode_mfa_challenge_token(token: str) -> dict:
    return jwt.decode(token, Config.JWT_SECRET, algorithms=["HS256"])


@mfa_bp.route('/mfa/status', methods=['GET'])
def mfa_status():
    """Returns whether MFA is enabled for the currently authenticated user."""
    if not getattr(g, "user_id", None):
        return jsonify({"success": False, "message": "Unauthorized"}), 401

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT mfa_enabled, mfa_enrolled_at FROM users WHERE id = %s", (g.user_id,))
        user = cursor.fetchone()
        if not user:
            return jsonify({"success": False, "message": "User not found"}), 404

        return jsonify({
            "success": True,
            "mfa_enabled": bool(user.get("mfa_enabled")),
            "mfa_enrolled_at": user.get("mfa_enrolled_at").isoformat() if user.get("mfa_enrolled_at") else None
        }), 200
    finally:
        close_safely(cursor, conn)


@mfa_bp.route('/mfa/enroll', methods=['POST'])
def enroll_mfa():
    """Initiates MFA enrollment for the authenticated user, generating a secret and QR code."""
    if not getattr(g, "user_id", None):
        return jsonify({"success": False, "message": "Unauthorized"}), 401

    from services.password_policy import verify_password
    data = request.get_json(silent=True) or {}
    reauth_required = os.environ.get("MFA_REAUTH_REQUIRED", "false").strip().lower() in ("1", "true", "yes")
    password = str(data.get("password", "") or "").strip()

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id, email, username, password_hash FROM users WHERE id = %s", (g.user_id,))
        user = cursor.fetchone()
        if not user:
            return jsonify({"success": False, "message": "User not found"}), 404
        if reauth_required or password:
            ok, _ = verify_password(password, user.get("password_hash") or "")
            if not ok:
                write_audit("auth.mfa.enroll_reauth_failed", "user", user["id"], result="FAILURE")
                return jsonify({"success": False, "message": "Password confirmation required to enroll MFA"}), 401

        secret = generate_mfa_secret()
        encrypted_secret = crypto_service.encrypt(secret, tenant_id=0, record_id=user["id"], field_name="mfa_secret")

        # Save secret in pending state (mfa_enabled stays false until verified)
        cursor.execute("UPDATE users SET mfa_secret_encrypted = %s WHERE id = %s", (encrypted_secret, user["id"]))
        conn.commit()

        totp_uri = get_totp_uri(secret, user["email"])
        qr_code_data = generate_qr_code_data_uri(totp_uri)

        write_audit("auth.mfa.enroll_initiated", "user", user["id"])
        return jsonify({
            "success": True,
            "secret": secret,
            "qr_code": qr_code_data,
            "uri": totp_uri
        }), 200
    finally:
        close_safely(cursor, conn)


@mfa_bp.route('/mfa/verify-enrollment', methods=['POST'])
@_limiter.limit("5 per minute")
def verify_enrollment():
    """Verifies the initial OTP code and activates MFA, returning 8 single-use recovery codes."""
    if not getattr(g, "user_id", None):
        return jsonify({"success": False, "message": "Unauthorized"}), 401

    data = request.get_json(silent=True) or {}
    otp = str(data.get("otp", "")).strip()
    if not otp:
        return jsonify({"success": False, "message": "OTP is required"}), 400

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id, mfa_secret_encrypted FROM users WHERE id = %s FOR UPDATE", (g.user_id,))
        user = cursor.fetchone()
        if not user or not user.get("mfa_secret_encrypted"):
            return jsonify({"success": False, "message": "MFA enrollment not initiated"}), 400

        secret = crypto_service.decrypt(user["mfa_secret_encrypted"], tenant_id=0, record_id=user["id"], field_name="mfa_secret")
        if not secret and getattr(g, "tenant_id", None):
            secret = crypto_service.decrypt(user["mfa_secret_encrypted"], tenant_id=g.tenant_id, record_id=user["id"], field_name="mfa_secret")
        if not secret or not verify_totp(secret, otp):
            write_audit("auth.mfa.enroll_failed", "user", user["id"], result="FAILURE")
            return jsonify({"success": False, "message": "Invalid authentication code"}), 400

        plain_codes, hashed_codes = generate_recovery_codes()
        cursor.execute("""
            UPDATE users
            SET mfa_enabled = TRUE,
                mfa_backup_codes_hash = %s,
                mfa_enrolled_at = CURRENT_TIMESTAMP
            WHERE id = %s
        """, (json.dumps(hashed_codes), user["id"]))
        conn.commit()

        write_audit("auth.mfa.enrolled", "user", user["id"])
        return jsonify({
            "success": True,
            "message": "Two-factor authentication successfully activated.",
            "recovery_codes": plain_codes
        }), 200
    finally:
        close_safely(cursor, conn)


@mfa_bp.route('/mfa/verify-login', methods=['POST'])
@_limiter.limit("5 per minute")
def verify_mfa_login():
    """Validates TOTP or recovery code against a pending MFA challenge token and finishes login."""
    data = request.get_json(silent=True) or {}
    challenge_token = data.get("mfa_token")
    otp = str(data.get("otp", "")).strip()
    recovery_code = str(data.get("recovery_code", "")).strip()

    if not challenge_token or (not otp and not recovery_code):
        return jsonify({"success": False, "message": "Challenge token and OTP or recovery code required"}), 400

    try:
        claims = decode_mfa_challenge_token(challenge_token)
        user_id = claims["user_id"]
        membership_id = claims["membership_id"]
        jti = claims.get("jti")
        if jti and _is_jti_consumed(jti):
            return jsonify({"success": False, "message": "This MFA challenge has already been used. Please log in again."}), 401
    except Exception:
        return jsonify({"success": False, "message": "Invalid or expired MFA session. Please log in again."}), 401

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM users WHERE id = %s FOR UPDATE", (user_id,))
        user = cursor.fetchone()
        if not user or user["account_status"] != "Active":
            return jsonify({"success": False, "message": "Account suspended or invalid"}), 403

        cursor.execute("""
            SELECT tm.id, tm.role, tm.tenant_id, tm.employee_id, t.status AS tenant_status
            FROM tenant_memberships tm JOIN tenants t ON t.id=tm.tenant_id
            WHERE tm.id = %s AND tm.user_id = %s AND tm.status='ACTIVE' AND t.status='ACTIVE'
        """, (membership_id, user_id))
        membership = cursor.fetchone()
        if not membership:
            return jsonify({"success": False, "message": "Active membership required"}), 403

        verified = False
        used_recovery = False

        time_step = int(time.time() // 30)
        if otp and user.get("mfa_secret_encrypted"):
            if _is_otp_replayed(user_id, time_step):
                write_audit("auth.mfa.login_replay_blocked", "session", result="DENIED", metadata={"user_id": user_id})
                return jsonify({"success": False, "message": "Code already used. Please wait for the next authenticator code."}), 400
            secret = crypto_service.decrypt(user["mfa_secret_encrypted"], tenant_id=0, record_id=user["id"], field_name="mfa_secret")
            if not secret:
                secret = crypto_service.decrypt(user["mfa_secret_encrypted"], tenant_id=membership["tenant_id"], record_id=user["id"], field_name="mfa_secret")
            if secret and verify_totp(secret, otp):
                verified = True
                _record_used_otp(user_id, time_step)

        if not verified and recovery_code and user.get("mfa_backup_codes_hash"):
            consumed, updated_hashes = verify_and_consume_recovery_code(recovery_code, user["mfa_backup_codes_hash"])
            if consumed:
                verified = True
                used_recovery = True
                cursor.execute("UPDATE users SET mfa_backup_codes_hash = %s WHERE id = %s", (json.dumps(updated_hashes), user["id"]))
                write_audit(
                    "auth.mfa.recovery_code_used",
                    "user",
                    user["id"],
                    result="SUCCESS",
                    metadata={"remaining_codes": len(updated_hashes)},
                )

        if not verified:
            write_audit("auth.mfa.login_failure", "session", result="FAILURE", metadata={"user_id": user_id})
            return jsonify({"success": False, "message": "Invalid code. Please try again."}), 401

        # Mark challenge token as consumed upon successful verification
        if jti:
            _consume_jti(jti, claims.get("exp", time.time() + 300))

        role = membership["role"]
        redirect_path = "/dashboard" if role in ("COMPANY_ADMIN", "HR_ADMIN", "PLATFORM_SUPER_ADMIN") else "/employee/dashboard"
        response_role = "Administrator" if role in ("COMPANY_ADMIN", "HR_ADMIN", "PLATFORM_SUPER_ADMIN") else "Employee"

        tokens = issue_session(cursor, user, membership["id"])
        cursor.execute("UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE id = %s", (user["id"],))

        full_name = user["username"]
        profile_picture = None
        department = None
        employee_number = None
        if user.get("employee_id"):
            cursor.execute("SELECT first_name, last_name, profile_picture, department, employee_number FROM employees WHERE id = %s", (user["employee_id"],))
            emp = cursor.fetchone()
            if emp:
                profile_picture = emp.get("profile_picture")
                department = emp.get("department")
                employee_number = emp.get("employee_number")
                if emp.get("first_name"):
                    full_name = f"{emp['first_name']} {emp.get('last_name', '')}".strip()

        conn.commit()

        crm_sso_token = issue_crm_sso_token(user["email"], full_name, role)
        payload = {
            "success": True,
            "message": "Login successful",
            "token": tokens["token"],
            "role": response_role,
            "user_id": user["id"],
            "employee_id": user["employee_id"],
            "employee_number": employee_number,
            "username": user["username"],
            "email": user["email"],
            "full_name": full_name,
            "profile_picture": profile_picture,
            "department": department,
            "redirect_path": redirect_path,
            "crm_sso_token": crm_sso_token,
            "recovery_code_used": used_recovery
        }
        res = jsonify(payload)
        set_refresh_cookie(res, tokens["refresh_token"])
        write_audit("auth.mfa.login_success", "session", result="SUCCESS", metadata={"user_id": user_id, "used_recovery": used_recovery})
        return res, 200
    finally:
        close_safely(cursor, conn)


@mfa_bp.route('/mfa/step-up', methods=['POST'])
@_limiter.limit("5 per minute")
def step_up_mfa():
    """Issues a short-lived step-up MFA token after verifying current TOTP or recovery code."""
    if not getattr(g, "user_id", None):
        return jsonify({"success": False, "message": "Unauthorized"}), 401

    data = request.get_json(silent=True) or {}
    otp = str(data.get("otp", "")).strip()
    recovery_code = str(data.get("recovery_code", "")).strip()
    if not otp and not recovery_code:
        return jsonify({"success": False, "message": "OTP or recovery code required"}), 400

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id, mfa_enabled, mfa_secret_encrypted, mfa_backup_codes_hash FROM users WHERE id = %s FOR UPDATE", (g.user_id,))
        user = cursor.fetchone()
        if not user or not user.get("mfa_enabled"):
            return jsonify({"success": False, "message": "MFA is not enabled"}), 400

        verified = False
        time_step = int(time.time() // 30)
        if otp and user.get("mfa_secret_encrypted"):
            if _is_otp_replayed(g.user_id, time_step):
                return jsonify({"success": False, "message": "Code already used"}), 400
            secret = crypto_service.decrypt(user["mfa_secret_encrypted"], tenant_id=0, record_id=user["id"], field_name="mfa_secret")
            if not secret and getattr(g, "tenant_id", None):
                secret = crypto_service.decrypt(user["mfa_secret_encrypted"], tenant_id=g.tenant_id, record_id=user["id"], field_name="mfa_secret")
            if secret and verify_totp(secret, otp):
                verified = True
                _record_used_otp(g.user_id, time_step)

        if not verified and recovery_code and user.get("mfa_backup_codes_hash"):
            consumed, updated_hashes = verify_and_consume_recovery_code(recovery_code, user["mfa_backup_codes_hash"])
            if consumed:
                verified = True
                cursor.execute("UPDATE users SET mfa_backup_codes_hash = %s WHERE id = %s", (json.dumps(updated_hashes), user["id"]))
                conn.commit()
                write_audit("auth.mfa.recovery_code_used", "user", user["id"], result="SUCCESS", metadata={"context": "step_up"})

        if not verified:
            write_audit("auth.mfa.step_up_failed", "user", g.user_id, result="FAILURE")
            return jsonify({"success": False, "message": "Invalid authentication code"}), 401

        token = issue_step_up_token(g.user_id)
        write_audit("auth.mfa.step_up_success", "user", g.user_id)
        return jsonify({"success": True, "step_up_token": token}), 200
    finally:
        close_safely(cursor, conn)


@mfa_bp.route('/mfa/disable', methods=['POST'])
@_limiter.limit("5 per minute")
def disable_mfa():
    """Disables MFA after verifying user's primary password and active TOTP/recovery code."""
    if not getattr(g, "user_id", None):
        return jsonify({"success": False, "message": "Unauthorized"}), 401

    from services.password_policy import verify_password
    data = request.get_json(silent=True) or {}
    password = str(data.get("password", "")).strip()
    otp = str(data.get("otp", "")).strip()
    recovery_code = str(data.get("recovery_code", "")).strip()

    if not password:
        return jsonify({"success": False, "message": "Password confirmation is required"}), 400

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id, password_hash, mfa_enabled, mfa_secret_encrypted, mfa_backup_codes_hash FROM users WHERE id = %s FOR UPDATE", (g.user_id,))
        user = cursor.fetchone()
        ok, _ = verify_password(password, user.get("password_hash") if user else "")
        if not user or not ok:
            return jsonify({"success": False, "message": "Invalid password"}), 401

        if user.get("mfa_enabled"):
            reauth_mfa = os.environ.get("MFA_REAUTH_REQUIRED", "false").strip().lower() in ("1", "true", "yes")
            if reauth_mfa or otp or recovery_code:
                mfa_ok = False
                if otp and user.get("mfa_secret_encrypted"):
                    secret = crypto_service.decrypt(user["mfa_secret_encrypted"], tenant_id=0, record_id=user["id"], field_name="mfa_secret")
                    if not secret and getattr(g, "tenant_id", None):
                        secret = crypto_service.decrypt(user["mfa_secret_encrypted"], tenant_id=g.tenant_id, record_id=user["id"], field_name="mfa_secret")
                    mfa_ok = bool(secret and verify_totp(secret, otp))
                if not mfa_ok and recovery_code and user.get("mfa_backup_codes_hash"):
                    mfa_ok, _ = verify_and_consume_recovery_code(recovery_code, user["mfa_backup_codes_hash"])
                if not mfa_ok:
                    return jsonify({"success": False, "message": "Valid TOTP or recovery code required to disable MFA"}), 401

        cursor.execute("""
            UPDATE users
            SET mfa_enabled = FALSE,
                mfa_secret_encrypted = NULL,
                mfa_backup_codes_hash = NULL,
                mfa_enrolled_at = NULL
            WHERE id = %s
        """, (g.user_id,))
        conn.commit()

        write_audit("auth.mfa.disabled", "user", g.user_id)
        return jsonify({"success": True, "message": "MFA has been disabled"}), 200
    finally:
        close_safely(cursor, conn)
