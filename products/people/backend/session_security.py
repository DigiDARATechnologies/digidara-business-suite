"""Phase A/B credential versions, JWT claims/rotation, Redis JTI revocation, and rotating refresh families."""
import datetime
import hashlib
import hmac
import json
import logging
import os
import secrets
import threading
import time
from typing import Optional

import jwt

from config import Config

_logger = logging.getLogger('people.sessions')
_logger.setLevel(logging.INFO)
if not _logger.handlers:
    _logger.addHandler(logging.StreamHandler())

REFRESH_COOKIE_NAME = 'people_refresh'
REFRESH_COOKIE_MAX_AGE_SECONDS = int(os.environ.get('SESSION_ABSOLUTE_DAYS', '7')) * 24 * 60 * 60

_REVOKED_JTI_LOCK = threading.Lock()
_REVOKED_JTIS: dict[str, float] = {}
_REDIS_CLIENT = None


def _get_redis():
    global _REDIS_CLIENT
    if _REDIS_CLIENT is not None:
        return _REDIS_CLIENT
    uri = os.environ.get('RATELIMIT_STORAGE_URI', 'memory://')
    if uri.startswith(('redis://', 'rediss://')):
        try:
            import redis
            _REDIS_CLIENT = redis.from_url(uri, decode_responses=True, socket_connect_timeout=1, socket_timeout=1)
            _REDIS_CLIENT.ping()
            return _REDIS_CLIENT
        except Exception:
            _REDIS_CLIENT = None
    return None


def jwt_issuer() -> str:
    return os.environ.get('JWT_ISSUER', 'digidara-people')


def jwt_audience() -> str:
    return os.environ.get('JWT_AUDIENCE', 'digidara-people-api')


def jwt_signing_keys() -> dict[str, str]:
    """Return {kid: secret} map from JWT_SIGNING_KEYS or fallback to Config.JWT_SECRET."""
    raw = os.environ.get('JWT_SIGNING_KEYS', '').strip()
    if raw:
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict) and parsed:
                return {str(k): str(v) for k, v in parsed.items() if v}
        except Exception:
            keys = {}
            for item in raw.split(','):
                if ':' in item:
                    k, v = item.split(':', 1)
                    if k.strip() and v.strip():
                        keys[k.strip()] = v.strip()
            if keys:
                return keys
    return {'v1': Config.JWT_SECRET}


def active_jwt_kid() -> str:
    keys = jwt_signing_keys()
    kid = os.environ.get('JWT_ACTIVE_KID', 'v1').strip()
    return kid if kid in keys else next(iter(keys))


def revoke_jti(jti: str, ttl_seconds: int = 900) -> None:
    if not jti:
        return
    ttl = max(1, int(ttl_seconds))
    client = _get_redis()
    if client is not None:
        try:
            client.setex(f"revoked_jti:{jti}", ttl, "1")
            return
        except Exception:
            _logger.warning('redis_jti_revoke_failed')
    with _REVOKED_JTI_LOCK:
        _REVOKED_JTIS[jti] = time.time() + ttl


def is_jti_revoked(jti: str) -> bool:
    if not jti:
        return False
    client = _get_redis()
    if client is not None:
        try:
            return bool(client.exists(f"revoked_jti:{jti}"))
        except Exception:
            _logger.warning('redis_jti_check_failed')
    now = time.time()
    with _REVOKED_JTI_LOCK:
        expired = [k for k, exp in _REVOKED_JTIS.items() if exp < now]
        for k in expired:
            del _REVOKED_JTIS[k]
        return jti in _REVOKED_JTIS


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


def _ua_hash(user_agent: Optional[str]) -> Optional[str]:
    if not user_agent:
        return None
    return hashlib.sha256(str(user_agent).strip().encode('utf-8')).hexdigest()


def _ip_prefix(ip_address: Optional[str]) -> Optional[str]:
    if not ip_address:
        return None
    parts = str(ip_address).split('.')
    if len(parts) == 4:
        return '.'.join(parts[:3]) + '.0/24'
    return str(ip_address)[:32]


def _device_label(user_agent: Optional[str]) -> str:
    ua = str(user_agent or '').strip()
    if not ua:
        return 'Unknown device'
    return ua[:115]


def access_token(user, membership_id, family_id):
    now = datetime.datetime.now(datetime.timezone.utc)
    kid = active_jwt_kid()
    key = jwt_signing_keys()[kid]
    ttl_minutes = max(1, int(os.environ.get('ACCESS_TOKEN_TTL_MINUTES', '15')))
    return jwt.encode(
        {
            'user_id': user['id'],
            'membership_id': membership_id,
            'session_id': family_id,
            'credential_version': credential_version(user['password_hash']),
            'iss': jwt_issuer(),
            'aud': jwt_audience(),
            'jti': secrets.token_hex(16),
            'nbf': now,
            'iat': now,
            'exp': now + datetime.timedelta(minutes=ttl_minutes),
        },
        key,
        algorithm='HS256',
        headers={'kid': kid},
    )


def decode_access_token(token: str) -> dict:
    """Decode and validate JWT with algorithm pinning, kid lookup, iss/aud/nbf/exp, and JTI revocation."""
    header = jwt.get_unverified_header(token)
    alg = header.get('alg')
    if alg != 'HS256':
        raise jwt.InvalidAlgorithmError('Unsupported JWT algorithm')
    keys = jwt_signing_keys()
    kid = header.get('kid')
    if kid is not None:
        if kid not in keys:
            raise jwt.InvalidTokenError('Unknown signing key id')
        secret = keys[kid]
    else:
        secret = Config.JWT_SECRET

    unverified = jwt.decode(token, options={'verify_signature': False})
    strict_claims = (
        Config.ENVIRONMENT in ('production', 'prod')
        or os.environ.get('JWT_STRICT_CLAIMS', 'false').strip().lower() in ('1', 'true', 'yes')
        or ('iss' in unverified or 'aud' in unverified)
    )
    decode_kwargs = {'algorithms': ['HS256'], 'leeway': 5}
    if strict_claims:
        decode_kwargs['issuer'] = jwt_issuer()
        decode_kwargs['audience'] = jwt_audience()
    payload = jwt.decode(token, secret, **decode_kwargs)
    if is_jti_revoked(payload.get('jti')):
        raise jwt.InvalidTokenError('Token has been revoked')
    return payload


def issue_session(cursor, user, membership_id, family_id=None, expires_at=None, user_agent=None, ip_address=None):
    raw = secrets.token_urlsafe(48)
    family_id = family_id or secrets.token_hex(32)
    if expires_at is None:
        days = max(1, int(os.environ.get('SESSION_ABSOLUTE_DAYS', '7')))
        cursor.execute(f'SELECT DATE_ADD(CURRENT_TIMESTAMP, INTERVAL {days} DAY) AS expires_at')
        row = cursor.fetchone()
        expires_at = row['expires_at'] if isinstance(row, dict) else row[0]
    try:
        cursor.execute('''INSERT INTO refresh_tokens
            (user_id, token_hash, family_id, membership_id, credential_version, expires_at,
             last_activity_at, user_agent_hash, ip_prefix, device_label)
            VALUES (%s,%s,%s,%s,%s,%s,CURRENT_TIMESTAMP,%s,%s,%s)''',
            (user['id'], token_hash(raw), family_id, membership_id,
             credential_version(user['password_hash']), expires_at,
             _ua_hash(user_agent), _ip_prefix(ip_address), _device_label(user_agent)))
    except Exception:
        # Backward compatibility for pre-032 schemas / mocked cursors
        cursor.execute('''INSERT INTO refresh_tokens
            (user_id, token_hash, family_id, membership_id, credential_version, expires_at)
            VALUES (%s,%s,%s,%s,%s,%s)''',
            (user['id'], token_hash(raw), family_id, membership_id,
             credential_version(user['password_hash']), expires_at))
    return {'token': access_token(user, membership_id, family_id), 'refresh_token': raw}


def revoke_user_sessions(cursor, user_id, event='session_revocation'):
    cursor.execute('UPDATE refresh_tokens SET revoked_at=COALESCE(revoked_at,CURRENT_TIMESTAMP) WHERE user_id=%s', (user_id,))
    security_event(event, user_id)


def revoke_family(cursor, family_id, user_id, reuse=False):
    cursor.execute('UPDATE refresh_tokens SET revoked_at=COALESCE(revoked_at,CURRENT_TIMESTAMP) WHERE family_id=%s AND user_id=%s', (family_id, user_id))
    security_event('token_reuse' if reuse else 'session_revocation', user_id)


def list_active_sessions(cursor, user_id) -> list:
    try:
        cursor.execute('''
            SELECT family_id, device_label, ip_prefix, created_at, last_activity_at, expires_at
            FROM refresh_tokens
            WHERE user_id=%s AND rotated_at IS NULL AND revoked_at IS NULL AND expires_at>CURRENT_TIMESTAMP
            ORDER BY COALESCE(last_activity_at, created_at) DESC
        ''', (user_id,))
        rows = cursor.fetchall() or []
        return [
            {
                'session_id': r['family_id'],
                'device': r.get('device_label') or 'Unknown device',
                'ip_prefix': r.get('ip_prefix'),
                'created_at': r['created_at'].isoformat() if r.get('created_at') else None,
                'last_activity_at': r['last_activity_at'].isoformat() if r.get('last_activity_at') else None,
                'expires_at': r['expires_at'].isoformat() if r.get('expires_at') else None,
            }
            for r in rows
        ]
    except Exception:
        return []


def family_is_active(cursor, payload):
    if not isinstance(payload.get('session_id'), str):
        return False
    cursor.execute('''SELECT id FROM refresh_tokens WHERE family_id=%s AND user_id=%s
        AND membership_id=%s AND credential_version=%s AND rotated_at IS NULL
        AND revoked_at IS NULL AND expires_at>CURRENT_TIMESTAMP LIMIT 1''',
        (payload['session_id'], payload.get('user_id'), payload.get('membership_id'), payload.get('credential_version')))
    return bool(cursor.fetchone())


def _is_idle_expired(record: dict) -> bool:
    idle_minutes = int(os.environ.get('SESSION_IDLE_MINUTES', '60' if Config.ENVIRONMENT in ('production', 'prod') else '0'))
    if idle_minutes <= 0:
        return False
    last_act = record.get('last_activity_at') or record.get('created_at')
    if not last_act:
        return False
    if isinstance(last_act, datetime.datetime):
        now = datetime.datetime.now(last_act.tzinfo) if last_act.tzinfo else datetime.datetime.utcnow()
        return (now - last_act).total_seconds() > idle_minutes * 60
    return False


def exchange_session(raw, logout=False, user_agent=None, ip_address=None):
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
        if _is_idle_expired(record):
            revoke_family(cursor, record['family_id'], user['id'])
            conn.commit()
            security_event('idle_timeout', user['id'])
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
        context_changed = False
        stored_ua = record.get('user_agent_hash')
        incoming_ua = _ua_hash(user_agent)
        if stored_ua and incoming_ua and not hmac.compare_digest(stored_ua, incoming_ua):
            context_changed = True
            security_event('context_change', user['id'])
        result = issue_session(
            cursor, user, membership['id'], record['family_id'], record['expires_at'],
            user_agent=user_agent, ip_address=ip_address,
        )
        result['role'] = 'Administrator' if membership['role'] in ('COMPANY_ADMIN', 'HR_ADMIN', 'PLATFORM_SUPER_ADMIN') else 'Employee'
        result['role_key'] = membership['role']
        if context_changed:
            result['context_changed'] = True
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
