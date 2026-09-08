"""Tenant-scoped replay and delivery state. Provider transport remains disabled."""
import hashlib
import re
from datetime import datetime, timedelta, timezone

from services.integration_config import IntegrationError, integration

MAX_ATTEMPTS = 3
RETRY_DELAYS = (60, 120, 240)
SAFE_TOKEN = re.compile(r'[A-Za-z0-9_.:-]{1,128}')
TRANSITIONS = {
    'PENDING': {'SENDING', 'CANCELLED'},
    'SENDING': {'SENT', 'FAILED', 'RETRY_SCHEDULED'},
    'RETRY_SCHEDULED': {'SENDING', 'CANCELLED'},
    'SENT': {'DELIVERED', 'FAILED'},
    'FAILED': set(), 'DELIVERED': set(), 'CANCELLED': set(),
}


def safe_token(value, code='INVALID_EVENT'):
    if not isinstance(value, str) or not SAFE_TOKEN.fullmatch(value):
        raise IntegrationError(code)
    return value


def idempotency_key(tenant_id, integration_id, destination_id, purpose, business_key):
    values = (tenant_id, integration_id, destination_id)
    if any(type(value) is not int or value <= 0 for value in values):
        raise IntegrationError('INVALID_DELIVERY')
    purpose = safe_token(purpose, 'INVALID_DELIVERY')
    business_key = safe_token(business_key, 'INVALID_DELIVERY')
    material = f'v1:{tenant_id}:{integration_id}:{destination_id}:{purpose}:{business_key}'
    return hashlib.sha256(material.encode('ascii')).hexdigest()


def verify_webhook(provider, raw_body, signature, timestamp, secret, now=None):
    """No supported provider contract exists; reject rather than invent one."""
    del raw_body, signature, timestamp, secret, now
    safe_token(provider, 'UNSUPPORTED_WEBHOOK_PROVIDER')
    raise IntegrationError('WEBHOOK_VERIFICATION_UNAVAILABLE', 503)


def claim_webhook(conn, tenant_id, integration_id, provider, event_id, event_type):
    row = integration(conn, tenant_id, integration_id, lock=True)
    provider, event_id = safe_token(provider), safe_token(event_id)
    event_type = safe_token(event_type)
    if provider != row['provider']:
        raise IntegrationError('INVALID_EVENT')
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute('''INSERT INTO integration_webhook_events
                          (tenant_id,integration_id,provider,provider_event_id,event_type,signature_verified)
                          VALUES (%s,%s,%s,%s,%s,1)
                          ON DUPLICATE KEY UPDATE id=LAST_INSERT_ID(id)''',
                       (tenant_id,integration_id,provider,event_id,event_type))
        created = cursor.rowcount == 1
        event = cursor.lastrowid
        return event, created
    finally:
        cursor.close()


def claim_delivery(conn, tenant_id, integration_id, destination_id, purpose, business_key):
    row = integration(conn, tenant_id, integration_id, lock=True)
    if row['integration_type'] != 'whatsapp' or not row['enabled']:
        raise IntegrationError('INTEGRATION_UNAVAILABLE', 403)
    key = idempotency_key(tenant_id, integration_id, destination_id, purpose, business_key)
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute('''SELECT id FROM tenant_integration_destinations
                          WHERE id=%s AND tenant_id=%s AND integration_id=%s
                          AND enabled=1 AND verified=1 FOR SHARE''',
                       (destination_id, tenant_id, integration_id))
        if not cursor.fetchone():
            raise IntegrationError('DESTINATION_UNAVAILABLE', 403)
        cursor.execute('''INSERT INTO integration_deliveries
                          (tenant_id,integration_id,destination_id,purpose,idempotency_key)
                          VALUES (%s,%s,%s,%s,%s)
                          ON DUPLICATE KEY UPDATE id=LAST_INSERT_ID(id)''',
                       (tenant_id, integration_id, destination_id, purpose, key))
        return cursor.lastrowid, cursor.rowcount == 1
    finally:
        cursor.close()


def transition(conn, tenant_id, integration_id, delivery_id, target, *, message_id=None,
               error_code=None, now=None):
    now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute('''SELECT * FROM integration_deliveries WHERE id=%s AND tenant_id=%s
                          AND integration_id=%s FOR UPDATE''', (delivery_id, tenant_id, integration_id))
        row = cursor.fetchone()
        if not row:
            raise IntegrationError('NOT_FOUND', 404)
        if target == row['status']:
            return row
        if target not in TRANSITIONS[row['status']]:
            raise IntegrationError('INVALID_DELIVERY_TRANSITION', 409)
        attempts = row['attempt_count']
        next_retry = None
        if target == 'SENDING':
            if attempts >= MAX_ATTEMPTS:
                raise IntegrationError('DELIVERY_ATTEMPTS_EXHAUSTED', 409)
            attempts += 1
            cursor.execute('''INSERT INTO integration_delivery_attempts
                              (tenant_id,integration_id,delivery_id,attempt_number,status,started_at)
                              VALUES (%s,%s,%s,%s,'SENDING',%s)''',
                           (tenant_id, integration_id, delivery_id, attempts, now))
        elif target == 'RETRY_SCHEDULED':
            next_retry = now + timedelta(seconds=RETRY_DELAYS[max(0, attempts - 1)])
        if message_id is not None:
            message_id = safe_token(message_id, 'INVALID_PROVIDER_MESSAGE')
        if error_code is not None:
            error_code = safe_token(error_code, 'INVALID_DELIVERY_ERROR')
        cursor.execute('''UPDATE integration_deliveries SET status=%s,attempt_count=%s,
                          last_attempt_at=%s,next_retry_at=%s,provider_message_id=COALESCE(%s,provider_message_id),
                          last_error_code=%s WHERE id=%s AND tenant_id=%s AND integration_id=%s''',
                       (target, attempts, now if target in ('SENDING','SENT','FAILED','RETRY_SCHEDULED') else row['last_attempt_at'],
                        next_retry, message_id, error_code, delivery_id, tenant_id, integration_id))
        if target in ('SENT', 'FAILED'):
            cursor.execute('''UPDATE integration_delivery_attempts SET status=%s,completed_at=%s,error_code=%s
                              WHERE delivery_id=%s AND attempt_number=%s''',
                           (target, now, error_code, delivery_id, attempts))
        cursor.execute('SELECT * FROM integration_deliveries WHERE id=%s', (delivery_id,))
        return cursor.fetchone()
    finally:
        cursor.close()


def apply_receipt(conn, tenant_id, integration_id, provider_message_id, delivered):
    message_id = safe_token(provider_message_id, 'INVALID_PROVIDER_MESSAGE')
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute('''SELECT id,status FROM integration_deliveries WHERE tenant_id=%s
                          AND integration_id=%s AND provider_message_id=%s FOR UPDATE''',
                       (tenant_id, integration_id, message_id))
        row = cursor.fetchone()
        if not row:
            return None
        target = 'DELIVERED' if delivered else 'FAILED'
        if row['status'] == target or row['status'] in ('DELIVERED','FAILED','CANCELLED'):
            return row
        return transition(conn, tenant_id, integration_id, row['id'], target)
    finally:
        cursor.close()


def due_deliveries(conn, tenant_id, now=None, limit=100):
    now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    limit = min(100, max(1, int(limit)))
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute('''SELECT * FROM integration_deliveries WHERE tenant_id=%s
                          AND status='RETRY_SCHEDULED' AND next_retry_at<=%s
                          ORDER BY next_retry_at,id LIMIT %s FOR UPDATE SKIP LOCKED''',
                       (tenant_id, now, limit))
        return cursor.fetchall()
    finally:
        cursor.close()


def public_delivery(row):
    return {key: row[key] for key in ('id','integration_id','destination_id','purpose','status',
                                      'attempt_count','provider_message_id','last_error_code',
                                      'last_attempt_at','next_retry_at','created_at','updated_at')}


def list_deliveries(conn, tenant_id, integration_id):
    integration(conn, tenant_id, integration_id)
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute('''SELECT * FROM integration_deliveries WHERE tenant_id=%s
                          AND integration_id=%s ORDER BY id DESC LIMIT 100''',
                       (tenant_id, integration_id))
        return [public_delivery(row) for row in cursor.fetchall()]
    finally:
        cursor.close()
