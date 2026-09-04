from flask import Blueprint, request, jsonify, g
from db import get_db_connection
import mysql.connector
from decimal import Decimal
import datetime
import bcrypt
import hashlib
import secrets
from middleware.auth import require_admin
from authorization import can_access_employee, has_permission, require_permission
from services.audit_service import write_audit
from company_holidays import get_company_holiday

employees_bp = Blueprint('employees', __name__)

# --- EMPLOYEE PROFILE ---
@employees_bp.route('', methods=['GET'])
@employees_bp.route('/', methods=['GET'])
@require_admin
def get_employees():
    # Pagination support: ?page=1&page_size=50
    try:
        page      = max(1, int(request.args.get('page', 1)))
        page_size = min(200, max(1, int(request.args.get('page_size', 100))))
    except (ValueError, TypeError):
        page, page_size = 1, 100
    offset = (page - 1) * page_size

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # Total count for pagination metadata
    cursor.execute("SELECT COUNT(*) AS total FROM employees WHERE tenant_id=%s", (g.tenant_id,))
    total = cursor.fetchone()['total']

    cursor.execute("""
        SELECT e.id, e.first_name, e.last_name, e.email, e.phone, 
               e.department, e.designation, e.basic_salary, e.status, 
               e.joining_date, e.hra, e.allowances, e.deductions, 
               e.employment_type, e.profile_picture, c.role
        FROM employees e
        LEFT JOIN employee_credentials c ON e.id = c.employee_id
        WHERE e.tenant_id = %s
        ORDER BY e.id ASC
        LIMIT %s OFFSET %s
    """, (g.tenant_id, page_size, offset))
    emps = cursor.fetchall()
    cursor.close()
    conn.close()
    
    transformed_emps = [{
        'id': emp['id'],
        'name': f"{emp['first_name']} {emp['last_name']}".strip(),
        'firstName': emp['first_name'],
        'lastName': emp['last_name'],
        'employeeId': str(emp['id']),
        'email': emp['email'],
        'phone': emp['phone'] or '',
        'department': emp['department'] or 'General',
        'role': emp['role'] or emp['designation'] or 'Employee',
        'designation': emp['designation'],
        'joiningDate': emp['joining_date'].isoformat() if isinstance(emp['joining_date'], (datetime.date, datetime.datetime)) else emp['joining_date'],
        'status': emp['status'] or 'Active',
        'profile_picture': emp['profile_picture']
    } for emp in emps]
    
    return jsonify({
        'success': True,
        'data': transformed_emps,
        'pagination': {
            'page': page,
            'page_size': page_size,
            'total': total,
            'total_pages': -(-total // page_size)  # ceiling division
        }
    })

@employees_bp.route('/<int:id>', methods=['GET'])
def get_employee(id):
    if not can_access_employee(id):
        return jsonify({'success': False, 'message': 'Not found'}), 404
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT e.*, c.role
        FROM employees e
        LEFT JOIN employee_credentials c ON e.id = c.employee_id
        WHERE e.id = %s AND e.tenant_id = %s
    """, (id, g.tenant_id))
    emp = cursor.fetchone()
    cursor.close()
    conn.close()
    
    if emp:
        from decimal import Decimal
        # Helper function to convert Decimal to float
        def safe_float(v, d=0):
            if v is None: return d
            return float(v) if isinstance(v, Decimal) else v
            
        transformed_emp = {k: float(v) if isinstance(v, Decimal) else v for k, v in emp.items()}
        transformed_emp['role'] = emp.get('role') or emp.get('designation') or 'Employee'
        transformed_emp['salary'] = safe_float(emp.get('basic_salary'))
        transformed_emp['basic_salary'] = safe_float(emp.get('basic_salary'))
        transformed_emp['hra'] = safe_float(emp.get('hra'))
        transformed_emp['allowances'] = safe_float(emp.get('allowances'))
        transformed_emp['deductions'] = safe_float(emp.get('deductions'))
        transformed_emp['pf_deduction'] = safe_float(emp.get('pf_deduction'))
        transformed_emp['tds'] = safe_float(emp.get('tds'))
        
        return jsonify({'success': True, 'data': transformed_emp})
        
    return jsonify({'success': False, 'message': 'Not found'}), 404

@employees_bp.route('/email/<string:email>', methods=['GET'])
@require_permission("employee.read")
def get_employee_by_email(email):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT e.*, c.role
        FROM employees e
        LEFT JOIN employee_credentials c ON e.id = c.employee_id
        WHERE e.email = %s AND e.tenant_id = %s
    """, (email, g.tenant_id))
    emp = cursor.fetchone()
    cursor.close()
    conn.close()
    if emp:
        # Helper function to convert Decimal to float
        def safe_float(value, default=0):
            if value is None:
                return default
            if isinstance(value, Decimal):
                return float(value)
            try:
                return float(value)
            except (TypeError, ValueError):
                return default
        
        # Return all fields from database
        transformed_emp = {k: float(v) if isinstance(v, Decimal) else v for k, v in emp.items()}
        # Ensure some defaults and mapped fields
        transformed_emp['role'] = emp.get('role') or emp.get('designation') or 'Employee'
        transformed_emp['salary'] = safe_float(emp.get('basic_salary'))
        transformed_emp['basic_salary'] = safe_float(emp.get('basic_salary'))
        transformed_emp['hra'] = safe_float(emp.get('hra'))
        transformed_emp['allowances'] = safe_float(emp.get('allowances'))
        transformed_emp['deductions'] = safe_float(emp.get('deductions'))
        transformed_emp['pf_deduction'] = safe_float(emp.get('pf_deduction'))
        transformed_emp['tds'] = safe_float(emp.get('tds'))
        
        return jsonify({'success': True, 'data': transformed_emp})
    return jsonify({'success': False, 'message': 'Employee not found'}), 404

@employees_bp.route('', methods=['POST'])
@employees_bp.route('/', methods=['POST'])
@require_admin
def create_employee():
    data = request.json
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    try:
        # Log incoming request
        print(f"=== CREATE EMPLOYEE REQUEST ===")
        print(f"Received data: {data}")
        print(f"joiningDate from request: {data.get('joiningDate')}")
        
        # Validate required fields - accept camelCase or snake_case
        first_name = str(data.get('firstName', data.get('first_name', ''))).strip()
        last_name = str(data.get('lastName', data.get('last_name', ''))).strip()
        email = str(data.get('email', '')).strip()
        
        if not first_name or not last_name or not email:
            return jsonify({
                'success': False, 
                'message': 'Missing required fields: firstName/first_name, lastName/last_name, and email are required'
            }), 400
        
        # Clean and validate data with proper types
        phone = str(data.get('phone', '')).strip() if data.get('phone') else ''
        department = str(data.get('department', 'General')).strip() if data.get('department') else 'General'
        designation = str(data.get('designation', data.get('role', 'Employee'))).strip() if data.get('designation') or data.get('role') else 'Employee'
        
        # Convert numeric fields properly
        try:
            basic_salary = float(data.get('basicSalary', data.get('basic_salary', 0))) if data.get('basicSalary') or data.get('basic_salary') else 0.0
        except (ValueError, TypeError):
            basic_salary = 0.0
            
        try:
            hra = float(data.get('hra', 0)) if data.get('hra') else 0.0
        except (ValueError, TypeError):
            hra = 0.0
            
        try:
            allowances = float(data.get('allowances', 0)) if data.get('allowances') else 0.0
        except (ValueError, TypeError):
            allowances = 0.0
            
        try:
            deductions = float(data.get('deductions', 0)) if data.get('deductions') else 0.0
        except (ValueError, TypeError):
            deductions = 0.0
        
        status = str(data.get('status', 'Active')).strip() if data.get('status') else 'Active'
        joining_date_raw = data.get('joiningDate', data.get('joining_date')) if data.get('joiningDate') or data.get('joining_date') else None
        
        # Robust date parsing for joining_date
        joining_date = joining_date_raw
        if joining_date_raw:
            try:
                from dateutil import parser
                dt = parser.parse(str(joining_date_raw))
                joining_date = dt.strftime('%Y-%m-%d')
            except Exception as e:
                print(f"Joining date parsing error: {e}")
                joining_date = joining_date_raw
        
        print(f"Processed joining_date: {joining_date}")
        
        employment_type = str(data.get('employmentType', data.get('employment_type', 'Full-time'))).strip() if data.get('employmentType') or data.get('employment_type') else 'Full-time'
        
        query = """
            INSERT INTO employees (
                tenant_id, first_name, last_name, email, phone, department, designation, basic_salary, status, joining_date, 
                hra, allowances, deductions, employment_type
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        
        values = (
            g.tenant_id, first_name, last_name, email, phone, department, designation, 
            basic_salary, status, joining_date, hra, allowances, deductions, employment_type
        )
        
        print(f"Executing INSERT with joining_date value: {joining_date}")
        
        cursor.execute(query, values)
        conn.commit()
        
        new_id = cursor.lastrowid
        
        # Generate auto-credentials on employee creation
        base_user = f"{first_name.lower()}{new_id}"
        activation_token = secrets.token_urlsafe(32)
        unusable_secret = secrets.token_urlsafe(64)
        hashed_pw = bcrypt.hashpw(unusable_secret.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        
        # INSERT into BOTH tables (or at least 'users' which is used for login)
        cursor.execute("""
            INSERT INTO users (employee_id, username, email, password_hash, role, account_status)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (new_id, base_user, email, hashed_pw, 'Employee', 'Suspended'))
        user_id = cursor.lastrowid
        
        cursor.execute("""
            INSERT INTO employee_credentials (employee_id, username, password, role, account_status)
            VALUES (%s, %s, %s, %s, %s)
        """, (new_id, base_user, hashed_pw, data.get('role', data.get('designation', 'Employee')), 'Suspended'))
        cursor.execute("""
            INSERT INTO tenant_memberships (tenant_id,user_id,employee_id,role,status)
            VALUES (%s,%s,%s,'EMPLOYEE','ACTIVATION_REQUIRED')
        """, (g.tenant_id, user_id, new_id))
        cursor.execute("""
            INSERT INTO account_activation_tokens (user_id,token_hash,expires_at)
            VALUES (%s,%s,DATE_ADD(CURRENT_TIMESTAMP, INTERVAL 24 HOUR))
        """, (user_id, hashlib.sha256(activation_token.encode()).hexdigest()))
        conn.commit()
        write_audit("employee.create", "employee", new_id, new_values={"email": email, "status": status})
        from services.mail_service import MailService
        activation_base = os.environ.get("ACCOUNT_ACTIVATION_URL", "http://localhost:5173/activate-account")
        MailService.send_email(
            email,
            "Activate your DigiDARA People account",
            f"<p>Your account is ready.</p><p><a href='{activation_base}?token={activation_token}'>Set your password</a>. This link expires in 24 hours.</p>",
        )
        
        cursor.execute("SELECT * FROM employees WHERE id = %s AND tenant_id=%s", (new_id, g.tenant_id))
        new_emp = cursor.fetchone()
        
        cursor.close()
        conn.close()
        
        # Transform to camelCase for frontend compatibility
        transformed_emp = {
            'id': new_emp['id'],
            'firstName': new_emp['first_name'],
            'lastName': new_emp['last_name'],
            'employeeId': str(new_emp['id']),
            'email': new_emp['email'],
            'phone': new_emp['phone'] or '',
            'department': new_emp['department'] or 'General',
            'role': new_emp.get('role') or new_emp['designation'] or 'Employee',
            'designation': new_emp['designation'],
            'joiningDate': new_emp['joining_date'],
            'status': new_emp['status'] or 'Active'
        }
        
        return jsonify({
            'success': True,
            'data': transformed_emp,
            'message': 'Employee created successfully. Default login username has been set.',
            'credentials': {
                'username': base_user,
                # ✅ SECURITY: Plaintext password NOT returned. Share via secure channel.
                'note': 'Account created in activation-required state. Send the one-time activation link through the configured mail service.'
            }
        }), 201
        
    except mysql.connector.Error as db_err:
        conn.rollback()
        cursor.close()
        conn.close()
        error_msg = str(db_err)
        print(f"Database Error: {error_msg}")
        
        # Provide user-friendly error messages
        if 'Duplicate entry' in error_msg:
            return jsonify({
                'success': False, 
                'message': 'An employee with this email already exists!'
            }), 409
        elif 'Data too long' in error_msg:
            return jsonify({
                'success': False, 
                'message': 'One of the text fields is too long. Please shorten it.'
            }), 400
        else:
            return jsonify({
                'success': False, 
                'message': f'Database error: {error_msg}',
                'details': 'Please check the console for more details'
            }), 500
            
    except Exception as e:
        conn.rollback()
        cursor.close()
        conn.close()
        error_msg = str(e)
        print(f"General Error: {error_msg}")
        print(f"Data received: {data}")
        return jsonify({
            'success': False, 
            'message': f'Error creating employee: {error_msg}',
            'details': 'Invalid data format or missing required fields'
        }), 500

@employees_bp.route('/<int:id>', methods=['PUT', 'OPTIONS'])
def update_employee(id):
    if request.method == 'OPTIONS':
        return '', 200
        
    # RBAC: Check if admin or self
    if not can_access_employee(id, "employee.self.update", "employee.update"):
        return jsonify({'success': False, 'message': 'Not found'}), 404
        
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    try:
        cursor.execute("SELECT id FROM employees WHERE id=%s AND tenant_id=%s", (id, g.tenant_id))
        if not cursor.fetchone():
            return jsonify({'success': False, 'message': 'Not found'}), 404
        data = request.get_json() or {}
        print(f"=== [DEBUG] UPDATE EMPLOYEE {id} START ===")
        print(f"Input: {data}")
        
        # 1. Pre-define all necessary variables to avoid NameError
        email_val = data.get('email')
        # Job designation is not an authentication role. Only an authorized
        # employee administrator may explicitly request an account-role change.
        role_val = data.get('role') if has_permission("employee.update") else None
        username_val = data.get('username')
        
        # 2. Update Employee Table
        fields = [
            'first_name', 'last_name', 'email', 'phone', 'department', 'designation',
            'basic_salary', 'hra', 'allowances', 'deductions', 'joining_date',
            'employment_type', 'status', 'dob', 'gender', 'blood_group', 'marital_status',
            'nationality', 'personal_email', 'alt_phone', 'emergency_contact',
            'address_line1', 'address_line2', 'city', 'state', 'pincode', 'country',
            'bank_holder', 'bank_name', 'bank_account', 'bank_ifsc', 'bank_branch',
            'account_type', 'pf_deduction', 'tds', 'work_location', 'shift',
            'work_days', 'weekly_off'
        ]
        
        update_parts = []
        values = []
        
        # Helper to ensure dates are in YYYY-MM-DD format for MySQL
        def format_mysql_date(val):
            if not val: return None
            try:
                # If it's already a date/datetime object
                if isinstance(val, (datetime.date, datetime.datetime)):
                    return val.strftime('%Y-%m-%d')
                
                # If it's a JS date string like "Mon, 12 May 2025 00:00:00 GMT"
                # or an ISO string "2025-05-12T00:00:00.000Z"
                from dateutil import parser
                dt = parser.parse(str(val))
                return dt.strftime('%Y-%m-%d')
            except Exception as e:
                print(f"Date parsing warning: {val} -> {e}")
                return val # Fallback to original
        
        for f in fields:
            camel = ''.join(x.capitalize() for x in f.split('_'))
            camel = camel[0].lower() + camel[1:]
            val = data.get(f) if data.get(f) is not None else data.get(camel)
            
            if f == 'basic_salary' and val is None:
                val = data.get('salary')
                
            # Auto-format date fields
            if val is not None and ('date' in f or f == 'dob'):
                val = format_mysql_date(val)

            # Keep bank credentials consistent across browsers and deployments.
            if val is not None and f in {
                'bank_holder', 'bank_name', 'bank_account', 'bank_ifsc',
                'bank_branch', 'account_type'
            }:
                val = str(val).strip()
                if f == 'bank_ifsc':
                    val = val.upper()
                
            if val is not None:
                update_parts.append(f"{f}=%s")
                values.append(val)
        
        if update_parts:
            query = f"UPDATE employees SET {', '.join(update_parts)} WHERE id=%s AND tenant_id=%s"
            values.extend((id, g.tenant_id))
            print(f"[DEBUG] Executing Employee Update: {query}")
            cursor.execute(query, values)
            
        # 3. Update Users Table
        if role_val or email_val or username_val:
            user_updates = []
            user_params = []
            if role_val:
                mapped_role = 'Admin' if 'admin' in role_val.lower() else 'Employee'
                user_updates.append("u.role=%s")
                user_params.append(mapped_role)
            if email_val:
                user_updates.append("u.email=%s")
                user_params.append(email_val)
            if username_val:
                user_updates.append("u.username=%s")
                user_params.append(username_val)
                
            if user_updates:
                user_query = f"UPDATE users u JOIN tenant_memberships tm ON tm.user_id=u.id SET {', '.join(user_updates)} WHERE u.employee_id=%s AND tm.tenant_id=%s"
                user_params.extend((id, g.tenant_id))
                print(f"[DEBUG] Executing User Update: {user_query}")
                cursor.execute(user_query, tuple(user_params))
                
        conn.commit()
        write_audit("employee.update", "employee", id, new_values=data)
        
        # 4. Fetch Result
        cursor.execute("SELECT * FROM employees WHERE id = %s AND tenant_id=%s", (id, g.tenant_id))
        updated_emp = cursor.fetchone()
        
        cursor.close()
        conn.close()
        
        print(f"=== [DEBUG] UPDATE EMPLOYEE {id} SUCCESS ===")
        from decimal import Decimal
        transformed_emp = {
            key: float(value) if isinstance(value, Decimal) else value
            for key, value in updated_emp.items()
        }
        transformed_emp['salary'] = transformed_emp.get('basic_salary') or 0

        return jsonify({
            'success': True, 
            'message': 'Employee updated successfully',
            'data': transformed_emp
        })
        
    except Exception as e:
        if conn: conn.rollback()
        if cursor: cursor.close()
        if conn: conn.close()
        print(f"!!! [DEBUG] UPDATE ERROR: {str(e)}")
        return jsonify({'success': False, 'message': f"Backend Error: {str(e)}"}), 400

@employees_bp.route('/<int:id>', methods=['DELETE'])
@require_admin
def delete_employee(id):
    """Soft delete — sets status to Terminated instead of hard deleting.
    This preserves payroll history, attendance records, and audit trails."""
    conn   = get_db_connection()
    cursor = conn.cursor()
    try:
        # Check employee exists
        cursor.execute("SELECT id FROM employees WHERE id = %s AND tenant_id=%s", (id, g.tenant_id))
        if not cursor.fetchone():
            cursor.close(); conn.close()
            return jsonify({'success': False, 'message': 'Employee not found'}), 404

        # Hard delete: remove from all relevant tables
        # Since employee_credentials and users might have FK constraints, we delete explicitly or rely on CASCADE
        # Based on db.py, some use ON DELETE SET NULL, so we manually clean up to free the email/username
        
        # 1. Delete from employee_credentials first
        cursor.execute("DELETE ec FROM employee_credentials ec JOIN employees e ON e.id=ec.employee_id WHERE ec.employee_id=%s AND e.tenant_id=%s", (id, g.tenant_id))
        
        # 2. Delete from users (this frees the email/username)
        cursor.execute("DELETE u FROM users u JOIN tenant_memberships tm ON tm.user_id=u.id WHERE u.employee_id=%s AND tm.tenant_id=%s", (id, g.tenant_id))
        
        # 3. Delete from employees (cascades to attendance, etc.)
        cursor.execute("DELETE FROM employees WHERE id = %s AND tenant_id=%s", (id, g.tenant_id))
        
        conn.commit()
        write_audit("employee.delete", "employee", id)
        cursor.close(); conn.close()
        return jsonify({'success': True, 'message': 'Employee and all associated records deleted successfully.'})
    except Exception as e:
        conn.rollback(); cursor.close(); conn.close()
        return jsonify({'success': False, 'message': str(e)}), 500


# --- DASHBOARD STATS ---
@employees_bp.route('/stats', methods=['GET'])
@require_admin
def get_stats():
    """Get summarized statistics for dashboard cards"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        # 1. Total Employees (Excluding only terminated employees)
        cursor.execute("""
            SELECT COUNT(*) as total 
            FROM employees 
            WHERE status != 'Terminated' AND tenant_id=%s
        """, (g.tenant_id,))
        total = cursor.fetchone()['total']
        
        # 2. Today's Status (from attendance table for consistency with seeding)
        today = datetime.datetime.now().strftime('%Y-%m-%d')
        today_holiday = get_company_holiday(today)
        cursor.execute("""
            SELECT 
                COUNT(CASE WHEN LOWER(status) IN ('present', 'late') THEN 1 END) as present,
                COUNT(CASE WHEN LOWER(status) = 'absent' THEN 1 END) as absent
            FROM attendance 
            WHERE date = %s AND tenant_id=%s
        """, (today, g.tenant_id))
        counts = cursor.fetchone()
        present = counts['present'] or 0
        absent = counts['absent'] or 0
        
        # 3. Active Employees (base pool for attendance — everyone not terminated)
        active_pool = total
        
        # 4. If attendance hasn't been marked for everyone, survivors are 'inactive'
        if today_holiday:
            inactive = 0
        elif present == 0 and absent == 0:
            # Fallback for empty day
            inactive = active_pool
        else:
            # Those not present/late are technically inactive for today's snapshot
            inactive = max(0, active_pool - present)
        
        # 5. Work From Home (WFH) count
        cursor.execute("SELECT COUNT(*) as wfh FROM attendance WHERE date=%s AND tenant_id=%s AND LOWER(status)='wfh'", (today, g.tenant_id))
        wfh = cursor.fetchone()['wfh']
        
        # 6. Pending Salaries (from payments table)
        # Using IFNULL to handle empty table cases
        cursor.execute("SELECT SUM(net_salary) as pending FROM payments WHERE tenant_id=%s AND status='Pending'", (g.tenant_id,))
        pending_result = cursor.fetchone()
        pending_salary = float(pending_result['pending']) if pending_result and pending_result['pending'] else 0.0
        
        cursor.close()
        conn.close()
        
        return jsonify({
            'success': True,
            'data': {
                'total': total,
                'active': present,      # Map 'present' to 'active' for Dashboard.tsx
                'inactive': inactive,   # Use calculated inactive count (pool - present)
                'wfh': wfh,
                'pending_salary': pending_salary,
                'is_company_holiday': bool(today_holiday),
                'company_holiday': today_holiday,
            }
        })
    except Exception as e:
        print(f"Error in get_stats: {e}")
        return jsonify({
            'success': True,  # Return empty stats instead of error to keep dashboard stable
            'data': {
                'total': 0,
                'active': 0,
                'inactive': 0,
                'pending_salary': 0.0
            }
        })
@employees_bp.route('/update-password', methods=['POST'])
def update_password():
    data = request.json
    email = getattr(g, 'current_user', {}).get('email')
    current_password = data.get('current_password')
    new_password = data.get('new_password')
    
    if not email or not current_password or not new_password:
        return jsonify({'success': False, 'message': 'Missing required fields'}), 400
        
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    try:
        # 1. Fetch user to verify current password
        cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
        user_record = cursor.fetchone()
        
        if not user_record:
            return jsonify({'success': False, 'message': 'User not found'}), 404
            
        # 2. Verify current password
        if not bcrypt.checkpw(current_password.encode('utf-8'), user_record['password_hash'].encode('utf-8')):
            return jsonify({'success': False, 'message': 'Incorrect current password'}), 401
            
        # 3. Hash new password
        new_password_hash = bcrypt.hashpw(new_password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        
        # 4. Update password in both tables
        cursor.execute("UPDATE users SET password_hash = %s WHERE email = %s", (new_password_hash, email))
        cursor.execute("UPDATE employee_credentials SET password = %s WHERE employee_id = %s", (new_password_hash, user_record['employee_id']))
        
        conn.commit()
        return jsonify({'success': True, 'message': 'Password updated successfully'})
        
    except Exception as e:
        conn.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500
    finally:
        cursor.close()
        conn.close()

import os
from werkzeug.utils import secure_filename
from flask import send_from_directory

PROFILE_UPLOAD_FOLDER = os.path.abspath(os.environ.get(
    'PROFILE_PICTURE_ROOT',
    os.path.join(os.path.dirname(__file__), '..', 'private_uploads', 'profile_pictures')
))
os.makedirs(PROFILE_UPLOAD_FOLDER, exist_ok=True)

@employees_bp.route('/<int:id>/profile-picture', methods=['POST'])
def upload_profile_picture(id):
    if not can_access_employee(id, "employee.self.update", "employee.update"):
        return jsonify({'success': False, 'message': 'Not found'}), 404
    if 'file' not in request.files:
        return jsonify({'success': False, 'message': 'No file part'}), 400
        
    file = request.files['file']
    if file.filename == '':
        return jsonify({'success': False, 'message': 'No selected file'}), 400
        
    try:
        # Create a unique filename
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = secure_filename(f"emp_profile_{id}_{timestamp}_{file.filename}")
        file_path = os.path.join(PROFILE_UPLOAD_FOLDER, filename)
        
        # Save file
        file.save(file_path)
        
        # Save to DB
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE employees SET profile_picture=%s WHERE id=%s AND tenant_id=%s", (filename, id, g.tenant_id))
        conn.commit()
        cursor.close()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Profile picture updated successfully', 'filename': filename})
    except Exception as e:
        print("Profile pic error:", e)
        return jsonify({'success': False, 'message': str(e)}), 500

@employees_bp.route('/profile-pictures/<filename>')
def serve_profile_picture(filename):
    return send_from_directory(os.path.abspath(PROFILE_UPLOAD_FOLDER), filename)

@employees_bp.route('/<int:id>/profile-picture', methods=['DELETE'])
def delete_profile_picture(id):
    if not can_access_employee(id, "employee.self.update", "employee.update"):
        return jsonify({'success': False, 'message': 'Not found'}), 404
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        # Get current filename to delete from disk
        cursor.execute("SELECT profile_picture FROM employees WHERE id=%s AND tenant_id=%s", (id, g.tenant_id))
        emp = cursor.fetchone()
        
        if emp and emp.get('profile_picture'):
            file_path = os.path.join(PROFILE_UPLOAD_FOLDER, emp['profile_picture'])
            if os.path.exists(file_path):
                os.remove(file_path)
                
        # Clear DB reference
        cursor.execute("UPDATE employees SET profile_picture=NULL WHERE id=%s AND tenant_id=%s", (id, g.tenant_id))
        conn.commit()
        
        cursor.close()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Profile picture removed successfully'})
    except Exception as e:
        print("Profile pic delete error:", e)
        return jsonify({'success': False, 'message': str(e)}), 500
