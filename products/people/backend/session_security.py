"""Phase A credential versions plus server-managed rotating refresh families."""
import hashlib
import hmac
import datetime
import logging
import secrets

import jwt

from config import Config

_logger = logging.getLogger('people.sessions')
_logger.setLevel(logging.INFO)
if not _logger.handlers:
    _logger.addHandler(logging.StreamHandler())

REFRESH_COOKIE_NAME = 'people_refresh'
REFRESH_COOKIE_MAX_AGE_SECONDS = 7 * 24 * 60 * 60


def legacy_refresh_body_allowed():
    """Temporary test/developer compatibility only; production is cookie-only."""
    return Config.ENVIRONMENT not in ('production', 'prod')


def set_refresh_cookie(response, refresh_token):
    response.set_cookie(
        REFRESH_COOKIE_NAME, refresh_token, max_age=REFRESH_COOKIE_MAX_AGE_SECONDS,
        httponly=True, secure=Config.ENVIRONMENT in ('production', 'prod'),
        samesite='Lax', path='/api/',
    )
    return response


def clear_refresh_cookie(response):
    response.delete_cookie(REFRESH_COOKIE_NAME, path='/api/',
                           secure=Config.ENVIRONMENT in ('production', 'prod'), samesite='Lax')
    return response

def credential_version(password_hash):
    return hmac.new(Config.JWT_SECRET.encode(),
                    ("access-version:" + password_hash).encode(), hashlib.sha256).hexdigest()


def session_is_current(payload, password_hash):
    version = payload.get("credential_version")
    return isinstance(version, str) and bool(password_hash) and hmac.compare_digest(
        version, credential_version(password_hash))


def security_event(event, user_id=None):
    # Fixed event names and numeric identity only; never log session credentials.
    _logger.info('session_event=%s user_id=%s', event, user_id)


def token_hash(raw):
    return hashlib.sha256(raw.encode('ascii')).hexdigest()


def valid_token_input(raw):
    return isinstance(raw, str) and len(raw) == 64 and all(c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_' for c in raw)


def access_token(user, membership_id, family_id):
    now = datetime.datetime.now(datetime.timezone.utc)
    return jwt.encode({'user_id': user['id'], 'membership_id': membership_id,
                       'session_id': family_id, 'credential_version': credential_version(user['password_hash']),
                       'iat': now, 'exp': now + datetime.timedelta(minutes=15)}, Config.JWT_SECRET, algorithm='HS256')


def issue_session(cursor, user, membership_id, family_id=None, expires_at=None):
    raw = secrets.token_urlsafe(48)
    family_id = family_id or secrets.token_hex(32)
    if expires_at is None:
        cursor.execute('SELECT DATE_ADD(CURRENT_TIMESTAMP, INTERVAL 7 DAY) AS expires_at')
        row = cursor.fetchone()
        expires_at = row['expires_at'] if isinstance(row, dict) else row[0]
    cursor.execute('''INSERT INTO refresh_tokens
        (user_id, token_hash, family_id, membership_id, credential_version, expires_at)
        VALUES (%s,%s,%s,%s,%s,%s)''',
        (user['id'], token_hash(raw), family_id, membership_id, credential_version(user['password_hash']), expires_at))
    return {'token': access_token(user, membership_id, family_id), 'refresh_token': raw}


def revoke_user_sessions(cursor, user_id, event='session_revocation'):
    cursor.execute('UPDATE refresh_tokens SET revoked_at=COALESCE(revoked_at,CURRENT_TIMESTAMP) WHERE user_id=%s', (user_id,))
    security_event(event, user_id)


def revoke_family(cursor, family_id, user_id, reuse=False):
    cursor.execute('UPDATE refresh_tokens SET revoked_at=COALESCE(revoked_at,CURRENT_TIMESTAMP) WHERE family_id=%s AND user_id=%s', (family_id, user_id))
    security_event('token_reuse' if reuse else 'session_revocation', user_id)


def family_is_active(cursor, payload):
    if not isinstance(payload.get('session_id'), str):
        return False
    cursor.execute('''SELECT id FROM refresh_tokens WHERE family_id=%s AND user_id=%s
        AND membership_id=%s AND credential_version=%s AND rotated_at IS NULL
        AND revoked_at IS NULL AND expires_at>CURRENT_TIMESTAMP LIMIT 1''',
        (payload['session_id'], payload.get('user_id'), payload.get('membership_id'), payload.get('credential_version')))
    return bool(cursor.fetchone())


def exchange_session(raw, logout=False):
    """Serialize on the user row before token/family locks, including replay races."""
    if not valid_token_input(raw):
        security_event('refresh_rejection' if not logout else 'logout')
        return None
    from db import get_db_connection
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        digest = token_hash(raw)
        cursor.execute('SELECT user_id FROM refresh_tokens WHERE token_hash=%s', (digest,))
        lookup = cursor.fetchone()
        if not lookup:
            security_event('refresh_rejection' if not logout else 'logout')
            return None
        # All operations in this module use the same lock order. Locking reads see
        # committed rotations even under MySQL's default repeatable-read isolation.
        cursor.execute('SELECT * FROM users WHERE id=%s FOR UPDATE', (lookup['user_id'],))
        user = cursor.fetchone()
        cursor.execute('SELECT *, expires_at>CURRENT_TIMESTAMP AS unexpired FROM refresh_tokens WHERE token_hash=%s FOR UPDATE', (digest,))
        record = cursor.fetchone()
        if not user or not record:
            return None
        if logout:
            revoke_family(cursor, record['family_id'], user['id'])
            conn.commit()
            security_event('logout', user['id'])
            return {}
        if record['rotated_at'] or record['revoked_at']:
            cursor.execute('UPDATE refresh_tokens SET reuse_detected_at=CURRENT_TIMESTAMP WHERE id=%s', (record['id'],))
            revoke_family(cursor, record['family_id'], user['id'], reuse=True)
            conn.commit()
            return None
        cursor.execute('''SELECT tm.*, t.status AS tenant_status, e.status AS employee_status
            FROM tenant_memberships tm JOIN tenants t ON t.id=tm.tenant_id
            LEFT JOIN employees e ON e.id=tm.employee_id AND e.tenant_id=tm.tenant_id
            WHERE tm.id=%s AND tm.user_id=%s FOR UPDATE''', (record['membership_id'], user['id']))
        membership = cursor.fetchone()
        if not session_is_current(record, user['password_hash']) or user['account_status'] != 'Active':
            revoke_user_sessions(cursor, user['id'], 'password_or_account_revocation')
            conn.commit()
            return None
        if (not record['unexpired'] or not membership or membership['status'] != 'ACTIVE'
                or membership['tenant_status'] != 'ACTIVE'
                or (membership['employee_id'] and membership['employee_status'] != 'Active')):
            revoke_family(cursor, record['family_id'], user['id'])
            conn.commit()
            return None
        cursor.execute('UPDATE refresh_tokens SET rotated_at=CURRENT_TIMESTAMP WHERE id=%s AND rotated_at IS NULL AND revoked_at IS NULL', (record['id'],))
        if cursor.rowcount != 1:
            conn.rollback()
            return None
        result = issue_session(cursor, user, membership['id'], record['family_id'], record['expires_at'])
        result['role'] = 'Administrator' if membership['role'] in ('COMPANY_ADMIN', 'HR_ADMIN', 'PLATFORM_SUPER_ADMIN') else 'Employee'
        result['role_key'] = membership['role']
        conn.commit()
        security_event('refresh_success', user['id'])
        return result
    except Exception:
        conn.rollback()
        security_event('refresh_rejection')
        raise
    finally:
        cursor.close()
        conn.close()
