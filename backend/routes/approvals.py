from flask import Blueprint, request, jsonify, g
from db import get_db_connection
from authorization import require_permission
from services.audit_service import write_audit

approvals_bp = Blueprint('approvals', __name__)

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
            l.start_date, 
            l.end_date, 
            l.reason, 
            l.status,
            l.admin_remark
        FROM leave_requests l
        LEFT JOIN employees e ON l.employee_id=e.id AND l.tenant_id=e.tenant_id
        WHERE l.tenant_id=%s
        ORDER BY 
            CASE WHEN l.status = 'Pending' THEN 0 ELSE 1 END,
            l.id DESC
    """
    cursor.execute(query, (g.tenant_id,))
    leaves = cursor.fetchall()
    cursor.close()
    conn.close()
    return jsonify({'success': True, 'data': leaves})

@approvals_bp.route('/leave/demo', methods=['POST'])
@require_permission("leave.approve")
def create_demo_leaves():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT id FROM employees WHERE tenant_id=%s LIMIT 3", (g.tenant_id,))
    employees = cursor.fetchall()

    if not employees:
        cursor.close()
        conn.close()
        return jsonify({'success': False, 'message': 'No employees found'})

    import random
    from datetime import datetime, timedelta

    demo_leaves = []
    base_date = datetime.now()

    for emp in employees:
        start_date = base_date + timedelta(days=random.randint(1, 14))
        end_date = start_date + timedelta(days=random.randint(1, 3))
        reasons = ["Sick Leave", "Personal matters", "Family emergency", "Vacation"]
        reason = random.choice(reasons)
        
        cursor.execute(
            "INSERT INTO leave_requests (tenant_id, employee_id, start_date, end_date, reason, status) VALUES (%s,%s,%s,%s,%s,'Pending')",
            (g.tenant_id, emp['id'], start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d'), reason)
        )
    
    conn.commit()
    cursor.close()
    conn.close()
    
    return jsonify({'success': True, 'message': 'Demo leaves created successfully'})

@approvals_bp.route('/leave/<int:id>', methods=['PUT'])
@require_permission("leave.approve")
def update_leave(id):
    data = request.json or {}
    status = data.get('status', '').strip().capitalize()
    admin_remark = data.get('admin_remark', '')

    if status not in ['Approved', 'Rejected', 'Pending']:
        return jsonify({'success': False, 'message': 'Invalid status. Use Approved, Rejected, or Pending.'}), 400
        
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE leave_requests SET status=%s, admin_remark=%s WHERE id=%s AND tenant_id=%s", (status, admin_remark, id, g.tenant_id))
    if cursor.rowcount != 1:
        conn.rollback(); cursor.close(); conn.close()
        return jsonify({'success': False, 'message': 'Not found'}), 404
    conn.commit()
    cursor.close()
    conn.close()
    write_audit("leave.approval", "leave_request", id, metadata={"status": status})
    return jsonify({'success': True, 'message': f'Leave {status}'})

@approvals_bp.route('/workflow', methods=['GET'])
@require_permission("leave.approve")
def get_workflow():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    query = """
        SELECT l.id, COALESCE(e.first_name, 'Unknown') as first_name, COALESCE(e.last_name, 'Employee') as last_name, l.start_date, l.end_date, l.status, l.admin_remark
        FROM leave_requests l
        LEFT JOIN employees e ON l.employee_id=e.id AND l.tenant_id=e.tenant_id
        WHERE l.status != 'Pending' AND l.tenant_id=%s
        ORDER BY l.created_at DESC
    """
    cursor.execute(query, (g.tenant_id,))
    history = cursor.fetchall()
    cursor.close()
    conn.close()
    return jsonify({'success': True, 'data': history})
