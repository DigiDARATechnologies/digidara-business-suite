from authorization import require_permission
from flask import Blueprint, request, jsonify, g
from db import get_db_connection
from datetime import datetime
from authorization import can_access_employee
from services.audit_service import write_audit

payroll_bp = Blueprint('payroll', __name__)

@payroll_bp.route('/calculate', methods=['POST'])
@require_permission("payroll.manage")
def calculate_payroll():
    month = request.json.get('month', datetime.today().strftime('%Y-%m'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # Simple logic: Fetch active employees and create a pending payment slip
    cursor.execute("SELECT id, basic_salary FROM employees WHERE tenant_id=%s AND status='Active'", (g.tenant_id,))
    employees = cursor.fetchall()
    
    count = 0
    for emp in employees:
        # Check if already calculated
        cursor.execute("SELECT id FROM payments WHERE tenant_id=%s AND employee_id=%s AND month=%s", (g.tenant_id, emp['id'], month))
        if not cursor.fetchone():
            sal = float(emp['basic_salary'] or 0)
            bonus = 0.00
            deductions = 0.00
            net = sal + bonus - deductions
            
            cursor.execute("""
                INSERT INTO payments (tenant_id, employee_id, month, basic_salary, net_salary)
                VALUES (%s, %s, %s, %s, %s)
            """, (g.tenant_id, emp['id'], month, sal, net))
            count += 1

    conn.commit()
    cursor.close()
    conn.close()
    write_audit("payroll.calculate", "payments", metadata={"month": month, "count": count})
    
    return jsonify({'success': True, 'message': f'Calculated for {count} employees for month {month}'})

@payroll_bp.route('/history', methods=['GET'])
@require_permission("payroll.read")
def get_payroll_history():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    query = """
        SELECT p.id, e.first_name, e.last_name, p.month, p.basic_salary, p.net_salary, p.status
        FROM payments p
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
        FROM payments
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
    cursor.execute("UPDATE payments SET status='Paid' WHERE tenant_id=%s AND month=%s AND status='Pending'", (g.tenant_id, month))
    count = cursor.rowcount
    conn.commit()
    cursor.close()
    conn.close()
    write_audit("payroll.finalize", "payments", metadata={"month": month, "count": count})
    
    return jsonify({'success': True, 'message': f'Locked {count} payroll records for {month}'})
    return jsonify({'success': True, 'message': f'Locked {count} payroll records for {month}'})
