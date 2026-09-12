from services.password_policy import valid_password, hash_password, PASSWORD_ERROR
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


def code_digest(user_id, challenge_id, code):
    message = f"password-reset:{user_id}:{challenge_id}:{code}"
    return hmac.new(Config.JWT_SECRET.encode(), message.encode(), hashlib.sha256).hexdigest()


def request_reset():
    data = request.get_json(silent=True) or {}
    email = str(data.get('email', '')).strip().lower()
    challenge_id = secrets.token_hex(32)
    code = str(secrets.randbelow(900000) + 100000)
    conn = get_db_connection(); cursor = conn.cursor(dictionary=True)
    try:
        # Serialize issuance and consumption on the account before locking challenges.
        cursor.execute("SELECT id, email, account_status FROM users WHERE LOWER(email)=%s FOR UPDATE", (email,))
        user = cursor.fetchone()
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
    return jsonify({'success': True, 'message': GENERIC_MESSAGE, 'challenge_id': challenge_id}), 200


def check_reset(consume=False):
    data = request.get_json(silent=True) or {}
    email = str(data.get('email', '')).strip().lower()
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
        cursor.execute("SELECT id, employee_id, account_status FROM users WHERE LOWER(email)=%s FOR UPDATE", (email,))
        user = cursor.fetchone()
        if not user or user['account_status'] != 'Active':
            return jsonify(invalid[0]), invalid[1]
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
            cursor.execute("UPDATE password_resets SET used=TRUE WHERE id=%s AND used=FALSE AND attempts<%s AND expires_at>CURRENT_TIMESTAMP", (record['id'], MAX_ATTEMPTS))
            if cursor.rowcount != 1:
                conn.rollback()
                return jsonify(invalid[0]), invalid[1]
            hashed = hash_password(password)
            cursor.execute("UPDATE users SET password_hash=%s WHERE id=%s", (hashed, user['id']))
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
