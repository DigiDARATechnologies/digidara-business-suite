import datetime
import logging
from db import get_db_connection

logger = logging.getLogger(__name__)

def auto_process_resignations(tenant_id):
    """
    Daily scheduler job: 
    Checks all resignation requests in 'Notice Period' status where 
    notice_period_end_date <= today and updates employee status to 'Resigned'.
    """
    logger.info("--- [RESIGNATION] Starting daily resignation processing job ---")
    conn = None
    try:
        conn = get_db_connection()
        if not conn:
            logger.error("--- [RESIGNATION] Database connection failed ---")
            return 0, "Database connection failed"

        cursor = conn.cursor(dictionary=True)
        today = datetime.date.today()

        # Find all Notice Period resignations past their end date
        cursor.execute("""
            SELECT r.id, r.employee_id, r.notice_period_end_date
            FROM resignation_requests r
            WHERE r.status = 'Notice Period'
              AND r.notice_period_end_date IS NOT NULL
              AND r.notice_period_end_date <= %s AND r.tenant_id=%s
        """, (today, tenant_id))
        due_resignations = cursor.fetchall()

        processed = 0
        for rec in due_resignations:
            emp_id = rec['employee_id']
            req_id = rec['id']
            logger.info(f"--- [RESIGNATION] Processing employee_id={emp_id}, request_id={req_id} ---")

            # Update employee status to Resigned
            cursor.execute(
                "UPDATE employees SET status='Resigned' WHERE id=%s AND tenant_id=%s",
                (emp_id, tenant_id)
            )
            # Update resignation request status to Resigned
            cursor.execute(
                "UPDATE resignation_requests SET status='Resigned' WHERE id=%s AND tenant_id=%s",
                (req_id, tenant_id)
            )
            processed += 1

        conn.commit()
        logger.info(f"--- [RESIGNATION] Daily job complete: {processed} employees moved to Resigned ---")
        return True, processed

    except Exception as e:
        logger.error(f"--- [RESIGNATION] Daily job error: {e} ---")
        if conn:
            conn.rollback()
        return False, str(e)
    finally:
        try:
            cursor.close()
        except Exception:
            pass
        if conn:
            conn.close()
