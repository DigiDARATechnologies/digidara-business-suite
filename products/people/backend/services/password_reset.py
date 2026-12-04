from services.password_policy import (
    valid_password, hash_password, is_password_reused, record_password_history, PASSWORD_ERROR
)
"""Short-lived, account-bound OTP challenges using the existing reset table."""
import hashlib
import hmac
import secrets

import bcrypt
from flask import jsonify, request
from config import Config
from db import get_db_connection
from services.mail_service import MailService

MAX_ATTEMPTS = 5
GENERIC_MESSAGE = "If the account is eligible, a reset code will be emailed."
TENANT_REQUIRED_MESSAGE = "Select your workspace to continue."


def code_digest(user_id, challenge_id, code):
    message = f"password-reset:{user_id}:{challenge_id}:{code}"
    return hmac.new(Config.JWT_SECRET.encode(), message.encode(), hashlib.sha256).hexdigest()


def _resolve_identity(cursor, email, tenant_slug):
    """Resolve a login identity by email, optionally bound to a workspace.

    Returns ``(user, workspaces)``. ``user`` is the single FOR UPDATE-locked
    match (or None); ``workspaces`` is non-empty when the email exists in
    multiple tenants and no workspace slug was supplied.
    """
    if tenant_slug:
        cursor.execute(
            "SELECT id, email, employee_id, account_status, password_hash FROM users "
            "WHERE LOWER(email)=%s AND tenant_id=(SELECT id FROM tenants WHERE slug=%s) FOR UPDATE",
            (email, tenant_slug))
        return cursor.fetchone(), []
    cursor.execute(
        "SELECT u.id, t.name AS tenant_name, t.slug AS tenant_slug FROM users u "
        "JOIN tenants t ON t.id=u.tenant_id WHERE LOWER(u.email)=%s ORDER BY u.id",
        (email,))
    rows = cursor.fetchall()
    if len(rows) <= 1:
        cursor.execute(
            "SELECT id, email, employee_id, account_status, password_hash FROM users WHERE LOWER(email)=%s FOR UPDATE",
            (email,))
        return cursor.fetchone(), []
    return None, [{'name': r['tenant_name'], 'slug': r['tenant_slug']} for r in rows]


def request_reset():
    data = request.get_json(silent=True) or {}
    email = str(data.get('email', '')).strip().lower()
    tenant_slug = str(data.get('tenant_slug') or '').strip().lower()
    challenge_id = secrets.token_hex(32)
    code = str(secrets.randbelow(900000) + 100000)
    conn = get_db_connection(); cursor = conn.cursor(dictionary=True)
    workspaces = []
    tenant_required = False
    try:
        # Serialize issuance and consumption on the account before locking challenges.
        user, workspaces = _resolve_identity(cursor, email, tenant_slug)
        tenant_required = user is None and bool(workspaces)
        if user and user['account_status'] == 'Active':
            cursor.execute("UPDATE password_resets SET used=TRUE WHERE user_id=%s AND used=FALSE", (user['id'],))
            cursor.execute("""INSERT INTO password_resets (user_id, token, challenge_id, attempts, expires_at)
                              VALUES (%s,%s,%s,0,DATE_ADD(CURRENT_TIMESTAMP, INTERVAL 15 MINUTE))""",
                           (user['id'], code_digest(user['id'], challenge_id, code), challenge_id))
            try:
                sent = MailService.send_otp_email(user['email'], code)
            except Exception:
                sent = False
            if not sent:
                cursor.execute("UPDATE password_resets SET used=TRUE WHERE challenge_id=%s", (challenge_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        # Same response for unknown accounts and unavailable delivery/storage.
    finally:
        cursor.close(); conn.close()
    payload = {'success': True, 'message': GENERIC_MESSAGE, 'challenge_id': challenge_id}
    if tenant_required:
        # The generic message is preserved; the flag + workspace list let the
        # client ask which workspace to reset in without revealing account status.
        payload['tenant_required'] = True
        payload['workspaces'] = workspaces
    return jsonify(payload), 200


def check_reset(consume=False):
    data = request.get_json(silent=True) or {}
    email = str(data.get('email', '')).strip().lower()
    tenant_slug = str(data.get('tenant_slug') or '').strip().lower()
    challenge = str(data.get('challenge_id', ''))
    code = str(data.get('token', ''))
    password = data.get('password')
    invalid = ({'success': False, 'message': 'Reset challenge is invalid or expired.'}, 400)
    if consume and not valid_password(password):
        return jsonify({'success': False, 'message': 'Password must contain 8 to 72 bytes.'}), 400
    if not email or len(challenge) != 64:
        return jsonify(invalid[0]), invalid[1]
    conn = get_db_connection(); cursor = conn.cursor(dictionary=True)
    try:
        user, workspaces = _resolve_identity(cursor, email, tenant_slug)
        if workspaces and user is None:
            return jsonify({'success': False, 'message': TENANT_REQUIRED_MESSAGE,
                            'code': 'TENANT_REQUIRED', 'workspaces': workspaces}), 400
        if not user or user['account_status'] != 'Active':
            return jsonify(invalid[0]), invalid[1]
        current_pw_hash = user.get('password_hash', '')
        cursor.execute("""SELECT id, token, attempts, used, expires_at > CURRENT_TIMESTAMP AS unexpired
                          FROM password_resets WHERE user_id=%s AND challenge_id=%s FOR UPDATE""", (user['id'], challenge))
        record = cursor.fetchone()
        if not record or record['used'] or not record['unexpired'] or record['attempts'] >= MAX_ATTEMPTS:
            return jsonify(invalid[0]), invalid[1]
        if not hmac.compare_digest(str(record['token']), code_digest(user['id'], challenge, code)):
            cursor.execute("UPDATE password_resets SET attempts=attempts+1 WHERE id=%s", (record['id'],))
            conn.commit()
            return jsonify(invalid[0]), invalid[1]
        if consume:
            if is_password_reused(cursor, user['id'], password, current_hash=current_pw_hash, limit=5):
                return jsonify({'success': False, 'message': 'Cannot reuse any of your last 5 passwords.'}), 400
            cursor.execute("UPDATE password_resets SET used=TRUE WHERE id=%s AND used=FALSE AND attempts<%s AND expires_at>CURRENT_TIMESTAMP", (record['id'], MAX_ATTEMPTS))
            if cursor.rowcount != 1:
                conn.rollback()
                return jsonify(invalid[0]), invalid[1]
            hashed = hash_password(password)
            cursor.execute("UPDATE users SET password_hash=%s, password_set_at=CURRENT_TIMESTAMP WHERE id=%s", (hashed, user['id']))
            record_password_history(cursor, user['id'], hashed, limit=5)
            if user['employee_id']:
                cursor.execute("UPDATE employee_credentials SET password=%s WHERE employee_id=%s", (hashed, user['employee_id']))
            cursor.execute("UPDATE password_resets SET used=TRUE WHERE user_id=%s AND used=FALSE", (user['id'],))
            cursor.execute("DELETE FROM refresh_tokens WHERE user_id=%s", (user['id'],))
            conn.commit()
        return jsonify({'success': True, 'message': 'Password updated. Sign in again.' if consume else 'Code verified.'}), 200
    except Exception:
        conn.rollback()
        return jsonify(invalid[0]), invalid[1]
    finally:
        cursor.close(); conn.close()
