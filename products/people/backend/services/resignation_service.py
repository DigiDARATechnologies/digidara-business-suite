"""Tenant-scoped transactional offboarding without deleting employee history."""
import datetime
import logging
from db import get_db_connection

logger = logging.getLogger(__name__)


def process_due_resignations(conn, tenant_id, today):
    """Caller owns the transaction. Lock requests before changing either record."""
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""SELECT r.id,r.employee_id FROM resignation_requests r
                       JOIN employees e ON e.id=r.employee_id AND e.tenant_id=r.tenant_id
                       WHERE r.tenant_id=%s AND r.status='Notice Period'
                       AND r.notice_period_end_date<=%s ORDER BY r.id FOR UPDATE""", (tenant_id,today))
        rows = cursor.fetchall()
        for row in rows:
            cursor.execute("UPDATE employees SET status='Resigned' WHERE id=%s AND tenant_id=%s",
                           (row['employee_id'],tenant_id))
            cursor.execute("""UPDATE resignation_requests SET status='Resigned'
                           WHERE id=%s AND tenant_id=%s AND status='Notice Period'""", (row['id'],tenant_id))
        return len(rows)
    finally:
        cursor.close()


def auto_process_resignations(tenant_id):
    """Legacy direct caller; row locks and one commit retain idempotency."""
    conn = get_db_connection()
    try:
        count = process_due_resignations(conn, tenant_id, datetime.date.today())
        conn.commit()
        return True, count
    except Exception:
        conn.rollback()
        logger.warning('Resignation processing failed')
        return False, 'resignation_processing_failed'
    finally:
        conn.close()
