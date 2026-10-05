from authorization import require_permission
from flask import Blueprint, request, jsonify, g
from db import get_db_connection
import datetime
import logging

resignation_bp = Blueprint('resignation', __name__)
logger = logging.getLogger(__name__)

def calculate_notice_period_end(approved_date):
    """Safely calculate approved_date + 2 months, accounting for varying month lengths."""
    month = approved_date.month - 1 + 2
    year = approved_date.year + month // 12
    month = month % 12 + 1
    day = min(approved_date.day, [31,
        29 if year % 4 == 0 and (year % 100 != 0 or year % 400 == 0) else 28,
        31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month-1])
    return datetime.date(year, month, day)

# --- Employee Endpoint: Apply Resignation ---
@resignation_bp.route('/apply', methods=['POST'])
def apply_resignation():
    employee_id = getattr(g, "employee_id", None)
    if not employee_id:
        return jsonify({"success": False, "error": "Employee profile not found for the logged-in user."}), 400

    data = request.json or {}
    reason = data.get('reason', '').strip()
    comments = data.get('comments', '').strip() or None

    if not reason:
        return jsonify({"success": False, "error": "Reason is required."}), 400

    conn = get_db_connection()
    if not conn:
        return jsonify({"success": False, "error": "Database connection error."}), 500

    try:
        cursor = conn.cursor(dictionary=True)

        # Validation: Check if a duplicate request exists with status Pending or Notice Period
        cursor.execute("""
            SELECT id, status FROM resignation_requests 
            WHERE employee_id=%s AND tenant_id=%s AND status IN ('Pending', 'Notice Period')
        """, (employee_id, g.tenant_id))
        existing = cursor.fetchone()

        if existing:
            return jsonify({
                "success": False,
                "error": f"You cannot submit a resignation request. You already have an active request in status '{existing['status']}'."
            }), 400

        # Insert resignation request
        applied_date = datetime.date.today()
        cursor.execute("""
            INSERT INTO resignation_requests (tenant_id,employee_id,reason,comments,applied_date,status)
            VALUES (%s,%s,%s,%s,%s,'Pending')
        """, (g.tenant_id, employee_id, reason, comments, applied_date))
        conn.commit()

        return jsonify({
            "success": True,
            "message": "Your resignation request has been submitted successfully."
        }), 201

    except Exception:
        conn.rollback()
        logger.warning("resignation_apply_failed")
        return jsonify({"success": False, "error": "Unable to submit the resignation request. Please try again."}), 500
    finally:
        cursor.close()
        conn.close()

# --- Employee Endpoint: Get My Resignation Status ---
@resignation_bp.route('/status', methods=['GET'])
def get_resignation_status():
    employee_id = getattr(g, "employee_id", None)
    if not employee_id:
        return jsonify({"success": False, "error": "Employee profile not found."}), 400

    conn = get_db_connection()
    if not conn:
        return jsonify({"success": False, "error": "Database error"}), 500

    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT id, reason, comments, applied_date, status, approved_date,
                   notice_period_end_date, rejection_reason, rejected_date
            FROM resignation_requests 
            WHERE employee_id=%s AND tenant_id=%s
            ORDER BY id DESC
        """, (employee_id, g.tenant_id))
        requests = cursor.fetchall()

        # Format dates for JSON
        for r in requests:
            for d_field in ['applied_date', 'approved_date', 'notice_period_end_date', 'rejected_date']:
                if r[d_field] and isinstance(r[d_field], (datetime.date, datetime.datetime)):
                    r[d_field] = r[d_field].isoformat()

        return jsonify({"success": True, "data": requests}), 200

    except Exception:
        logger.warning("resignation_status_fetch_failed")
        return jsonify({"success": False, "error": "Unable to load resignation status. Please try again."}), 500
    finally:
        cursor.close()
        conn.close()

# --- Admin Endpoint: Get All Resignation Requests ---
@resignation_bp.route('/admin/requests', methods=['GET'])
@require_permission("employee.read")
def get_all_requests():
    conn = get_db_connection()
    if not conn:
        return jsonify({"success": False, "error": "Database error"}), 500

    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT r.id, r.employee_id, r.reason, r.comments, r.applied_date, r.status,
                   r.approved_date, r.notice_period_end_date, r.rejection_reason, r.rejected_date,
                   CONCAT(e.first_name, ' ', e.last_name) AS employee_name,
                   e.department,
                   CONCAT(a.first_name, ' ', a.last_name) AS approved_by_name
            FROM resignation_requests r
            JOIN employees e ON r.employee_id=e.id AND r.tenant_id=e.tenant_id
            LEFT JOIN employees a ON r.approved_by=a.id AND r.tenant_id=a.tenant_id
            WHERE r.tenant_id=%s
            ORDER BY r.id DESC
        """, (g.tenant_id,))
        requests = cursor.fetchall()

        # Format dates for JSON
        for r in requests:
            for d_field in ['applied_date', 'approved_date', 'notice_period_end_date', 'rejected_date']:
                if r[d_field] and isinstance(r[d_field], (datetime.date, datetime.datetime)):
                    r[d_field] = r[d_field].isoformat()

        return jsonify({"success": True, "data": requests}), 200

    except Exception:
        logger.warning("resignation_admin_requests_fetch_failed")
        return jsonify({"success": False, "error": "Unable to load resignation requests. Please try again."}), 500
    finally:
        cursor.close()
        conn.close()

# --- Admin Endpoint: Approve Resignation Request ---
@resignation_bp.route('/admin/approve/<int:request_id>', methods=['POST'])
@require_permission("employee.update")
def approve_request(request_id):
    admin_employee_id = getattr(g, "employee_id", None)

    conn = get_db_connection()
    if not conn:
        return jsonify({"success": False, "error": "Database error"}), 500

    try:
        cursor = conn.cursor(dictionary=True)

        cursor.execute("SELECT * FROM resignation_requests WHERE id=%s AND tenant_id=%s", (request_id, g.tenant_id))
        request_record = cursor.fetchone()

        if not request_record:
            return jsonify({"success": False, "error": "Resignation request not found."}), 404

        if request_record['status'] != 'Pending':
            return jsonify({"success": False, "error": f"Cannot approve request with status '{request_record['status']}'."}), 400

        approved_date = datetime.date.today()
        notice_end_date = calculate_notice_period_end(approved_date)

        cursor.execute("""
            UPDATE resignation_requests 
            SET status = 'Notice Period', approved_by = %s, approved_date = %s, notice_period_end_date = %s
            WHERE id=%s AND tenant_id=%s
        """, (admin_employee_id, approved_date, notice_end_date, request_id, g.tenant_id))
        
        conn.commit()
        return jsonify({
            "success": True,
            "message": "Resignation request approved and set to Notice Period status.",
            "data": {
                "approved_date": approved_date.isoformat(),
                "notice_period_end_date": notice_end_date.isoformat()
            }
        }), 200

    except Exception:
        conn.rollback()
        logger.warning("resignation_approval_failed")
        return jsonify({"success": False, "error": "Unable to approve the resignation request. Please try again."}), 500
    finally:
        cursor.close()
        conn.close()

# --- Admin Endpoint: Reject Resignation Request ---
@resignation_bp.route('/admin/reject/<int:request_id>', methods=['POST'])
@require_permission("employee.update")
def reject_request(request_id):
    data = request.get_json(silent=True) or {}
    rejection_reason = str(data.get('reason') or '').strip()

    if not rejection_reason:
        return jsonify({
            "success": False,
            "error": "A rejection reason is required before rejecting a resignation request."
        }), 400

    if len(rejection_reason) > 1000:
        return jsonify({
            "success": False,
            "error": "The rejection reason must be 1000 characters or fewer."
        }), 400

    conn = get_db_connection()
    if not conn:
        return jsonify({"success": False, "error": "Database error"}), 500

    try:
        cursor = conn.cursor(dictionary=True)

        cursor.execute("SELECT * FROM resignation_requests WHERE id=%s AND tenant_id=%s", (request_id, g.tenant_id))
        request_record = cursor.fetchone()

        if not request_record:
            return jsonify({"success": False, "error": "Resignation request not found."}), 404

        if request_record['status'] != 'Pending':
            return jsonify({"success": False, "error": f"Cannot reject request with status '{request_record['status']}'."}), 400

        cursor.execute("""
            UPDATE resignation_requests 
            SET status = 'Rejected', rejection_reason = %s, rejected_date = %s
            WHERE id=%s AND tenant_id=%s
        """, (rejection_reason, datetime.date.today(), request_id, g.tenant_id))

        conn.commit()
        return jsonify({
            "success": True,
            "message": "Resignation request has been rejected.",
            "data": {
                "rejection_reason": rejection_reason,
                "rejected_date": datetime.date.today().isoformat()
            }
        }), 200

    except Exception:
        conn.rollback()
        logger.warning("resignation_rejection_failed")
        return jsonify({"success": False, "error": "Unable to reject the resignation request. Please try again."}), 500
    finally:
        cursor.close()
        conn.close()
