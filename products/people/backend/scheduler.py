"""Dedicated scheduler: python scheduler.py. Web workers never start APScheduler."""
import logging
import os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from apscheduler.schedulers.blocking import BlockingScheduler
from db import get_db_connection
from services.job_runner import execute, recover_due
from services.integration_config import legacy_hikcentral_owner
from services.integration_execution import execute_integration, owned_hikcentral_id
from services.resignation_service import process_due_resignations
from services.attendance_report_service import send_daily_attendance_report

logger = logging.getLogger('digidara.scheduler')
APP_TIMEZONE = os.environ.get('APP_TIMEZONE', 'Asia/Kolkata')


def active_tenants(owner_only=False):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        if owner_only:
            owner = legacy_hikcentral_owner(conn)
            return [owner['id']] if owner else []
        else:
            cursor.execute("SELECT id FROM tenants WHERE status='ACTIVE'")
        return [row[0] for row in cursor.fetchall()]
    finally:
        cursor.close()
        conn.close()


def tenant_active(conn, tenant_id, owner_only=False):
    if owner_only:
        return legacy_hikcentral_owner(conn,tenant_id) is not None
    cursor = conn.cursor()
    try:
        query = "SELECT id FROM tenants WHERE id=%s AND status='ACTIVE'"
        args = (tenant_id,)
        cursor.execute(query, args)
        return cursor.fetchone() is not None
    finally:
        cursor.close()


def resignation_job(conn, tenant_id, scheduled_for):
    if not tenant_active(conn, tenant_id):
        return 'skipped'
    # Stable cutoff across retries; the latest daily occurrence catches overdue work.
    cutoff = scheduled_for.replace(tzinfo=timezone.utc).astimezone(ZoneInfo(APP_TIMEZONE)).date()
    process_due_resignations(conn, tenant_id, cutoff)
    return 'succeeded'


def hikcentral_job(conn, tenant_id, scheduled_for):
    if not tenant_active(conn, tenant_id, owner_only=True):
        return 'skipped'
    _, integration_id = owned_hikcentral_id(conn, tenant_id)
    summary = execute_integration(conn, tenant_id, integration_id, 'sync_attendance')
    return {'status': 'succeeded', 'pending_activations': summary.pop('_pending_activations', [])}


def whatsapp_job(conn, tenant_id, scheduled_for):
    if not tenant_active(conn, tenant_id):
        return 'skipped'
    from services.whatsapp_service import OUTBOUND_DISABLED
    success, reason, _ = send_daily_attendance_report(tenant_id)
    if not success and reason == OUTBOUND_DISABLED:
        return 'skipped'
    raise RuntimeError('unexpected_outbound_result')


def morning_briefing_job(conn, tenant_id, scheduled_for):
    if not tenant_active(conn, tenant_id):
        return 'skipped'
    from services.ai_briefing_service import generate_executive_briefing
    generate_executive_briefing(tenant_id, force_refresh=False)
    return 'succeeded'


HANDLERS = {
    'resignation_daily': resignation_job,
    'whatsapp_daily': whatsapp_job,
    'hikcentral_sync': hikcentral_job,
    'morning_briefing_daily': morning_briefing_job,
}


def scheduled_occurrence(job_key, now=None):
    now = now or datetime.now(timezone.utc)
    if job_key == 'hikcentral_sync':
        seconds = max(1, int(os.environ.get('HIKCENTRAL_SYNC_INTERVAL_MINUTES', '30'))) * 60
        return datetime.fromtimestamp(int(now.timestamp()) // seconds * seconds, timezone.utc)
    local = now.astimezone(ZoneInfo(APP_TIMEZONE))
    if job_key == 'morning_briefing_daily':
        due = local.replace(hour=9, minute=30, second=0, microsecond=0)
    elif job_key == 'whatsapp_daily':
        due = local.replace(hour=11, minute=30, second=0, microsecond=0)
    else:
        due = local.replace(hour=0, minute=0, second=0, microsecond=0)
    if due > local:
        due -= timedelta(days=1)
    return due.astimezone(timezone.utc)


def dispatch(job_key, now=None):
    due = scheduled_occurrence(job_key, now)
    results = []
    for tenant_id in active_tenants(owner_only=job_key == 'hikcentral_sync'):
        try:
            results.append(execute(job_key,tenant_id,due,HANDLERS[job_key]))
        except Exception:
            logger.warning('Scheduled job unavailable; check database and migrations')
    return results


def sync_hikcentral():
    return dispatch('hikcentral_sync')


def auto_process_all_resignations():
    return dispatch('resignation_daily')


def auto_send_attendance_report():
    return dispatch('whatsapp_daily')


def wake():
    try:
        from services.tenant_file_cleanup import retry_cleanup
        retry_cleanup()
    except Exception:
        logger.warning('Tenant file cleanup unavailable; it will be retried')
    try:
        recover_due(HANDLERS)
    except Exception:
        logger.warning('Job recovery unavailable; check database and migrations')
    for key in HANDLERS:
        try:
            dispatch(key)
        except Exception:
            logger.warning('Job dispatch unavailable; check database and migrations')


def register_jobs(scheduler):
    if scheduler.get_job('people_durable_jobs') is None:
        scheduler.add_job(wake, 'interval', seconds=30, id='people_durable_jobs',
                          coalesce=True, max_instances=1,
                          next_run_time=datetime.now(timezone.utc))


def main():
    logging.basicConfig(level=logging.INFO)
    try:
        from services.runtime_readiness import check
        from db import get_db_connection
        ready,reason=check(get_db_connection)
        if not ready:
            logger.error('Scheduler not ready reason=%s',reason)
            raise SystemExit(1)
        scheduler = BlockingScheduler(timezone=APP_TIMEZONE)
        register_jobs(scheduler)
        logger.info('Dedicated durable scheduler starting; wake interval=30 seconds')
        scheduler.start()
    except Exception:
        logger.error('Scheduler startup failed; check configuration and migration status')
        raise SystemExit(1) from None


if __name__ == '__main__':
    main()
