"""MySQL-backed retries. Handlers use the claim connection and must not commit.

Session advisory locks have no expiring lease: a slow live worker cannot be
stolen from. Database writes and completion commit together. A lost connection
rolls back those writes and releases the lock; the next wake recovers the run.
"""
import hashlib
import logging
import uuid
from datetime import datetime, timedelta, timezone

from db import get_db_connection

logger = logging.getLogger(__name__)
MAX_ATTEMPTS = 3
GLOBAL_JOBS = frozenset()  # F1 has no explicitly global handlers.


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def occurrence_time(value):
    if value.tzinfo is not None:
        value = value.astimezone(timezone.utc).replace(tzinfo=None)
    return value.replace(microsecond=0)


def execute(job_key, tenant_id, scheduled_for, handler, *, connect=None):
    if not job_key or len(job_key) > 64 or not job_key.isascii():
        raise ValueError('Invalid job key')
    if tenant_id is None:
        if job_key not in GLOBAL_JOBS:
            raise ValueError('Job requires tenant scope')
    elif type(tenant_id) is not int or tenant_id <= 0:
        raise ValueError('Invalid tenant scope')
    scheduled_for = occurrence_time(scheduled_for)
    # Serialize occurrences of a job within its tenant too (HikCentral dedupe).
    conn = (connect or get_db_connection)()
    cursor = conn.cursor(dictionary=True)
    locked = False
    try:
        cursor.execute('SELECT DATABASE() AS db')
        database = cursor.fetchone()['db']
        lock_name = hashlib.sha256(f'{database}:{job_key}:{tenant_id}'.encode()).hexdigest()
        cursor.execute('''INSERT INTO scheduled_job_runs(job_key,tenant_id,scheduled_for)
                          VALUES (%s,%s,%s) ON DUPLICATE KEY UPDATE id=id''',
                       (job_key,tenant_id,scheduled_for))
        conn.commit()  # Queue before claiming: a busy occurrence remains recoverable.
        cursor.execute('SELECT GET_LOCK(%s,0) AS acquired', (lock_name,))
        locked = cursor.fetchone()['acquired'] == 1
        if not locked:
            return 'busy'
        cursor.execute('''SELECT * FROM scheduled_job_runs
                          WHERE job_key=%s AND tenant_scope=%s AND scheduled_for=%s FOR UPDATE''',
                       (job_key,tenant_id or 0,scheduled_for))
        run = cursor.fetchone()
        now = utcnow()
        if run['status'] in ('succeeded','skipped','failed') or scheduled_for > now:
            conn.commit()
            return run['status']
        if run['next_attempt_at'] and run['next_attempt_at'] > now:
            conn.commit()
            return 'retryable'
        # Acquiring the session lock proves a former running owner is gone.
        if run['status'] == 'running':
            cursor.execute("""UPDATE scheduled_job_attempts SET status='failed',
                           finished_at=%s,error_summary='worker_interrupted'
                           WHERE run_id=%s AND status='running'""", (now,run['id']))
        if run['attempt'] >= MAX_ATTEMPTS:
            cursor.execute("""UPDATE scheduled_job_runs SET status='failed',finished_at=%s,
                           execution_token=NULL,error_summary='attempt_limit',next_attempt_at=NULL WHERE id=%s""",
                           (now,run['id']))
            conn.commit()
            return 'failed'
        token = uuid.uuid4().hex
        attempt = run['attempt'] + 1
        cursor.execute("""UPDATE scheduled_job_runs SET status='running',attempt=%s,
                       execution_token=%s,started_at=%s,finished_at=NULL,next_attempt_at=NULL,
                       error_summary=NULL WHERE id=%s""", (attempt,token,now,run['id']))
        cursor.execute("""INSERT INTO scheduled_job_attempts
                       (run_id,attempt,execution_token,started_at,status) VALUES (%s,%s,%s,%s,'running')""",
                       (run['id'],attempt,token,now))
        conn.commit()
        pending_activations = []
        try:
            handler_result = handler(conn, tenant_id, scheduled_for)
            pending_activations = handler_result.get('pending_activations', []) if isinstance(handler_result, dict) else []
            result = handler_result.get('status') if isinstance(handler_result, dict) else handler_result
            if result not in ('succeeded','skipped'):
                raise RuntimeError('Invalid job result')
            error = 'outbound_ownership_unproven' if result == 'skipped' and job_key == 'whatsapp_daily' else None
        except Exception:
            conn.rollback()
            # Never persist exception text: driver/provider errors can contain secrets.
            result = 'retryable' if attempt < MAX_ATTEMPTS else 'failed'
            error = 'execution_failed'
            logger.warning('Scheduled job execution failed; run_id=%s attempt=%s', run['id'], attempt)
        finished = utcnow()
        next_at = finished + timedelta(seconds=60 * (2 ** (attempt-1))) if result == 'retryable' else None
        cursor.execute('''UPDATE scheduled_job_attempts SET status=%s,finished_at=%s,error_summary=%s
                          WHERE run_id=%s AND attempt=%s AND execution_token=%s''',
                       ('failed' if result == 'retryable' else result,finished,error,run['id'],attempt,token))
        cursor.execute('''UPDATE scheduled_job_runs SET status=%s,finished_at=%s,error_summary=%s,
                          next_attempt_at=%s,execution_token=NULL WHERE id=%s AND execution_token=%s''',
                       (result,finished,error,next_at,run['id'],token))
        conn.commit()
        if pending_activations:
            from services.activation_delivery import deliver_pending_activations
            deliver_pending_activations(pending_activations)
        return result
    finally:
        # Roll back before releasing ownership, including failures to record completion.
        try:
            conn.rollback()
            if locked:
                cursor.execute('SELECT RELEASE_LOCK(%s) AS released', (lock_name,))
                cursor.fetchone()
        except Exception:
            logger.warning('Scheduled job connection cleanup unavailable')
        finally:
            try:
                cursor.close()
            finally:
                conn.close()


def recover_due(handlers, *, connect=None, limit=100):
    factory = connect or get_db_connection
    conn = factory()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""SELECT job_key,tenant_id,scheduled_for FROM scheduled_job_runs
                       WHERE status IN ('pending','retryable','running') AND scheduled_for<=%s
                       AND (next_attempt_at IS NULL OR next_attempt_at<=%s)
                       ORDER BY scheduled_for,id LIMIT %s""", (utcnow(),utcnow(),limit))
        rows = cursor.fetchall()
    finally:
        cursor.close()
        conn.close()
    for row in rows:
        handler = handlers.get(row['job_key'])
        if handler:
            try:
                execute(row['job_key'],row['tenant_id'],row['scheduled_for'],handler,connect=factory)
            except Exception:
                logger.warning('Scheduled job recovery unavailable; check database and migrations')
