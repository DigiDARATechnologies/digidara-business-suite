from flask import Blueprint, request, jsonify, g
from db import get_db_connection
from authorization import require_permission
from services.audit_service import write_audit, close_safely
from services.leave_integrity import transition,LeaveError

approvals_bp = Blueprint('approvals', __name__)

# Approver tracking columns are selected explicitly so the approval queue and
# workflow history expose who acted and when, without changing row identity.
_APPROVER_SELECT = """            l.approved_by,
            l.approved_at,
            l.rejected_at,
            u.username AS approved_by_name"""

@approvals_bp.route('/leave', methods=['GET'])
@require_permission("leave.approve")
def get_pending_leaves():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    # Use LEFT JOIN to ensure requests show even if employee record is misconfigured
    query = """
        SELECT 
            l.id, 
            COALESCE(e.first_name, 'Unknown') as first_name, 
            COALESCE(e.last_name, 'Employee') as last_name, 
            l.employee_id, 
            COALESCE(e.employee_number, l.employee_id) AS employee_number,
            l.start_date, 
            l.end_date, 
            l.reason, 
            l.status,
            l.admin_remark,
""" + _APPROVER_SELECT + """
        FROM leave_requests l
        LEFT JOIN employees e ON l.employee_id=e.id AND l.tenant_id=e.tenant_id
        LEFT JOIN users u ON u.id=l.approved_by
        WHERE l.tenant_id=%s
        ORDER BY 
            CASE WHEN l.status = 'Pending' THEN 0 ELSE 1 END,
            l.id DESC
    """
    try:
        cursor.execute(query, (g.tenant_id,))
        leaves = cursor.fetchall()
        return jsonify({'success': True, 'data': leaves})
    finally:
        close_safely(cursor, conn)

@approvals_bp.route('/leave/<int:id>', methods=['PUT'])
@require_permission("leave.approve")
def update_leave(id):
    data = request.json or {}
    status = data.get('status', '').strip().capitalize()
    admin_remark = data.get('admin_remark', '')

    if status not in ['Approved', 'Rejected']:
        return jsonify({'success': False, 'message': 'Invalid status.'}), 400

    conn = get_db_connection()
    cursor = None
    try:
        # Governance check: the acting administrator must not decide on their
        # own request. The requester is resolved inside the same tenant scope
        # before any state change; platform admins without an employee profile
        # are unaffected.
        cursor = conn.cursor(dictionary=True)
        cursor.execute('SELECT employee_id FROM leave_requests WHERE id=%s AND tenant_id=%s', (id, g.tenant_id))
        row = cursor.fetchone()
        cursor.close()
        cursor = None
        if not row:
            return jsonify({'success': False, 'code': 'NOT_FOUND'}), 404
        actor_employee_id = getattr(g, 'employee_id', None)
        if actor_employee_id is not None and row['employee_id'] == actor_employee_id:
            write_audit("leave.approval", "leave_request", id, result="DENIED",
                        metadata={"reason": "self_approval", "status": status})
            return jsonify({'success': False,
                            'message': 'Approving or rejecting your own leave request is not allowed.',
                            'code': 'SELF_APPROVAL_FORBIDDEN'}), 403
        # Service locks the authoritative row with WHERE id=%s AND tenant_id=%s
        # and records the decision actor/timestamp.
        changed=transition(conn,g.tenant_id,id,status,admin_remark,actor_user_id=getattr(g, 'user_id', None))
        conn.commit()
        write_audit("leave.approval", "leave_request", id, metadata={"status": status})
        return jsonify({'success': True, 'message': f'Leave {status}','changed':changed})
    except LeaveError as error:
        conn.rollback(); return jsonify({'success':False,'code':error.code}),error.status
    finally: close_safely(cursor, conn)

@approvals_bp.route('/workflow', methods=['GET'])
@require_permission("leave.approve")
def get_workflow():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    query = """
        SELECT l.id, COALESCE(e.first_name, 'Unknown') as first_name, COALESCE(e.last_name, 'Employee') as last_name, l.start_date, l.end_date, l.status, l.admin_remark,
""" + _APPROVER_SELECT + """
        FROM leave_requests l
        LEFT JOIN employees e ON l.employee_id=e.id AND l.tenant_id=e.tenant_id
        LEFT JOIN users u ON u.id=l.approved_by
        WHERE l.status != 'Pending' AND l.tenant_id=%s
        ORDER BY l.created_at DESC
    """
    try:
        cursor.execute(query, (g.tenant_id,))
        history = cursor.fetchall()
        return jsonify({'success': True, 'data': history})
    finally:
        close_safely(cursor, conn)

