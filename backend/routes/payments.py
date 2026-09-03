from flask import Blueprint, request, jsonify, g
from db import get_db_connection
from authorization import can_access_employee, require_permission

payments_bp = Blueprint('payments', __name__)
# --- EMPLOYEE PAYMENTS ---
@payments_bp.route('/', methods=['GET'])
@require_permission("payroll.read")
def get_payments():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    query = """
        SELECT p.id, e.first_name, e.last_name, p.month, 
               p.basic_salary, p.bonus, p.deductions, p.net_salary, p.status as payment_status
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

@payments_bp.route('/', methods=['POST'])
@require_permission("payroll.manage")
def create_payment():
    data = request.json
    emp_id = data.get('employee_id')
    month = data.get('month')
    basic = float(data.get('basic_salary', 0))
    bonus = float(data.get('bonus', 0))
    deduct = float(data.get('deductions', 0))
    
    # Calculate securely in backend
    net = basic + bonus - deduct
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO payments (tenant_id, employee_id, month, basic_salary, bonus, deductions, net_salary, status)
        SELECT %s, id, %s, %s, %s, %s, %s, 'Pending' FROM employees WHERE id=%s AND tenant_id=%s
    """, (g.tenant_id, month, basic, bonus, deduct, net, emp_id, g.tenant_id))
    if cursor.rowcount != 1:
        conn.rollback(); cursor.close(); conn.close()
        return jsonify({'success': False, 'message': 'Employee not found'}), 404
    conn.commit()
    cursor.close()
    conn.close()
    
    return jsonify({'success': True, 'message': 'Payment created'})

@payments_bp.route('/employee/<int:emp_id>', methods=['GET'])
def get_employee_payments(emp_id):
    if not can_access_employee(emp_id, "payroll.self.read", "payroll.read"):
        return jsonify({'success': False, 'message': 'Not found'}), 404
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM payments WHERE employee_id=%s AND tenant_id=%s ORDER BY month DESC", (emp_id, g.tenant_id))
    records = cursor.fetchall()
    cursor.close()
    conn.close()
    return jsonify({'success': True, 'data': records})
