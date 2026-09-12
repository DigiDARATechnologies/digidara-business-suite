from authorization import require_permission
from flask import Blueprint, request, jsonify, g
from db import get_db_connection
from datetime import datetime
from authorization import can_access_employee
from services.audit_service import write_audit
from services import payroll_integrity as integrity

payroll_bp = Blueprint('payroll', __name__)

@payroll_bp.route('/calculate', methods=['POST'])
@require_permission("payroll.manage")
def calculate_payroll():
    month = request.json.get('month', datetime.today().strftime('%Y-%m'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    try:
        count=integrity.generate(conn,g.tenant_id,month)
        conn.commit()
    except integrity.PayrollError as error:
        conn.rollback(); cursor.close(); conn.close()
        return jsonify({'success':False,'code':error.code}),error.status
    cursor.close(); conn.close()
    write_audit("payroll.calculate", "payments", metadata={"month": month, "count": count})
    
    return jsonify({'success': True, 'message': f'Calculated for {count} employees for month {month}'})

@payroll_bp.route('/history', methods=['GET'])
@require_permission("payroll.read")
def get_payroll_history():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    query = """
        SELECT p.id, e.first_name, e.last_name, p.month, p.basic_salary, p.net_salary, p.status
        FROM payroll p
        JOIN employees e ON p.employee_id=e.id AND p.tenant_id=e.tenant_id
        WHERE p.tenant_id=%s
        ORDER BY p.month DESC
    """
    cursor.execute(query, (g.tenant_id,))
    payments = cursor.fetchall()
    cursor.close()
    conn.close()
    
    return jsonify({'success': True, 'data': payments})

@payroll_bp.route('/history/<int:emp_id>', methods=['GET'])
def get_employee_payroll_history(emp_id):
    if not can_access_employee(emp_id, "payroll.self.read", "payroll.read"):
        return jsonify({'success': False, 'message': 'Not found'}), 404
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    query = """
        SELECT id, month, basic_salary, net_salary, status, created_at
        FROM payroll
        WHERE employee_id=%s AND tenant_id=%s
        ORDER BY month DESC
    """
    cursor.execute(query, (emp_id, g.tenant_id))
    payments = cursor.fetchall()
    
    # Process Decimal objects for JSON serialization
    for p in payments:
        if 'basic_salary' in p and p['basic_salary']: p['basic_salary'] = float(p['basic_salary'])
        if 'net_salary' in p and p['net_salary']: p['net_salary'] = float(p['net_salary'])
        if 'created_at' in p and p['created_at']: p['created_at'] = p['created_at'].isoformat()

    cursor.close()
    conn.close()
    
    return jsonify({'success': True, 'data': payments})

@payroll_bp.route('/lock', methods=['POST'])
@require_permission("payroll.finalize")
def lock_payroll():
    month = request.json.get('month')
    if not month:
        return jsonify({'success': False, 'message': 'Month required'}), 400
        
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        integrity.month(month)
        cursor.execute("SELECT id FROM payroll WHERE tenant_id=%s AND month=%s AND status='Pending' ORDER BY id FOR UPDATE",(g.tenant_id,month))
        identifiers=[row['id'] for row in cursor.fetchall()]
        for identifier in identifiers: integrity.finalize(conn,g.tenant_id,identifier,g.user_id,datetime.now())
        count=len(identifiers)
    except integrity.PayrollError as error:
        conn.rollback(); cursor.close(); conn.close()
        return jsonify({'success':False,'code':error.code}),error.status
    conn.commit()
    cursor.close()
    conn.close()
    write_audit("payroll.finalize", "payments", metadata={"month": month, "count": count})
    
    return jsonify({'success': True, 'message': f'Locked {count} payroll records for {month}'})
    return jsonify({'success': True, 'message': f'Locked {count} payroll records for {month}'})
