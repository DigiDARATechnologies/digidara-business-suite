from services.password_policy import valid_password, hash_password, verify_password, PASSWORD_ERROR
from flask import Blueprint, request, jsonify, g
from db import get_db_connection
import mysql.connector
from decimal import Decimal
import datetime
import bcrypt
import hashlib
import logging
import secrets
from authorization import can_access_employee, has_permission, require_permission
from services.audit_service import write_audit, close_safely
from session_security import revoke_user_sessions
from services.chatbot_live_data import today_local
from services.workforce_validation import (
    ValidationError,
    generated_username,
    validate_employee_payload,
)
from services.employee_numbers import next_employee_number
from services.crypto_service import crypto_service
from services.masking_service import (
    mask_bank_account,
    mask_ifsc,
    mask_pan,
    mask_salary,
    mask_phone,
    mask_email,
)

employees_bp = Blueprint('employees', __name__)

SELF_UPDATE_FIELDS = frozenset({
    'first_name', 'last_name', 'phone', 'dob', 'gender', 'blood_group', 'marital_status',
    'nationality', 'personal_email', 'alt_phone', 'emergency_contact', 'address_line1',
    'address_line2', 'city', 'state', 'pincode', 'country', 'bank_holder', 'bank_name',
    'bank_account', 'bank_ifsc', 'bank_branch', 'account_type'
})
ADMIN_UPDATE_FIELDS = SELF_UPDATE_FIELDS | frozenset({
    'email', 'department', 'designation', 'basic_salary', 'hra', 'allowances',
    'deductions', 'joining_date', 'employment_type', 'status', 'pf_deduction', 'tds',
    'work_location', 'shift', 'work_days', 'weekly_off', 'upi_id', 'username', 'role'
})


def normalize_update_fields(data):
    aliases = {''.join([field.split('_')[0]] + [part.title() for part in field.split('_')[1:]]): field
               for field in ADMIN_UPDATE_FIELDS}
    aliases['salary'] = 'basic_salary'
    return {aliases.get(key, key): value for key, value in data.items()}


# Allow-list for user-controlled sorting on the employee directory. Values are
# developer-controlled SQL fragments; user input only selects the key and the
# direction, never raw SQL. e.id is always appended as a stable tiebreaker so
# pagination stays deterministic regardless of sort choice.
SORTABLE_COLUMNS = {
    'id': 'e.employee_number',
    'name': "CONCAT(e.first_name, ' ', e.last_name)",
    'email': 'e.email',
    'department': 'e.department',
    'designation': 'e.designation',
    'joining_date': 'e.joining_date',
    'status': 'e.status',
}


APPROVED_LEAVE_TODAY_SQL = """EXISTS (
    SELECT 1 FROM leave_requests filter_leave
    WHERE filter_leave.tenant_id = e.tenant_id
      AND filter_leave.employee_id = e.id
      AND LOWER(TRIM(filter_leave.status)) = 'approved'
      AND %s BETWEEN filter_leave.start_date AND filter_leave.end_date
)"""


# --- EMPLOYEE PROFILE ---
@employees_bp.route('', methods=['GET'])
@employees_bp.route('/', methods=['GET'])
@require_permission("employee.read")
def get_employees():
    # Pagination support: ?page=1&page_size=50
    try:
        page      = max(1, int(request.args.get('page', 1)))
        page_size = min(200, max(1, int(request.args.get('page_size', 100))))
    except (ValueError, TypeError):
        page, page_size = 1, 100
    offset = (page - 1) * page_size

    # Optional server-side sorting: ?sort=<key>&order=<asc|desc>. Defaults
    # use the tenant-local employee number when unspecified.
    sort_key = (request.args.get('sort') or '').strip().lower()
    order_key = (request.args.get('order') or 'asc').strip().lower()
    if sort_key and sort_key not in SORTABLE_COLUMNS:
        return jsonify({'success': False, 'message': 'Invalid sort field.'}), 400
    if order_key not in ('asc', 'desc'):
        return jsonify({'success': False, 'message': "Order must be 'asc' or 'desc'."}), 400
    if sort_key == 'joining_date':
        # MySQL sorts NULL before real dates in ascending order. Keep employees
        # whose joining date is unknown at the end for both directory choices.
        order_clause = f"ORDER BY (e.joining_date IS NULL) ASC, e.joining_date {order_key.upper()}, e.id ASC"
    elif sort_key:
        order_clause = f"ORDER BY {SORTABLE_COLUMNS[sort_key]} {order_key.upper()}, e.id ASC"
    else:
        order_clause = "ORDER BY e.employee_number ASC, e.id ASC"

    # Optional server-side search/filter support:
    # ?search=<term>&department_id=<int>&role=<designation>
    # &status=<Active|Inactive|On Leave|Approved Leave Today>
    # Every condition is a developer-controlled SQL fragment appended to the
    # WHERE clause; user input is bound exclusively through query parameters.
    conditions = ["e.tenant_id = %s"]
    params = [g.tenant_id]

    status_value = request.args.get('status', '')
    if status_value:
        if status_value == 'Approved Leave Today':
            conditions.append(APPROVED_LEAVE_TODAY_SQL)
            params.append(today_local())
        elif status_value == 'On Leave':
            # Match the effective status rendered by the directory: employees
            # are On Leave when the status is stored explicitly or an approved
            # leave request covers today.
            conditions.append("(LOWER(TRIM(e.status)) = %s OR " + APPROVED_LEAVE_TODAY_SQL + ")")
            params.extend(('on leave', today_local()))
        elif status_value == 'Active':
            conditions.append("LOWER(TRIM(e.status)) = %s")
            params.append('active')
            conditions.append("NOT " + APPROVED_LEAVE_TODAY_SQL)
            params.append(today_local())
        elif status_value == 'Inactive':
            conditions.append("LOWER(TRIM(e.status)) = %s")
            params.append('inactive')
        else:
            return jsonify({'success': False, 'message': "Status must be 'Active', 'Inactive', 'On Leave' or 'Approved Leave Today'."}), 400
    else:
        # Active employees stay visible, and so do stored "On Leave" rows -- the
        # directory renders an On Leave badge/filter for them.
        conditions.append("e.status IN ('Active', 'On Leave')")

    department_value = request.args.get('department_id', '')
    if department_value:
        if not department_value.isdigit() or int(department_value) <= 0:
            return jsonify({'success': False, 'message': 'department_id must be a positive integer.'}), 400
        # Tenant scoping comes from the shared WHERE fragment, so a department
        # that exists in another tenant simply yields an empty result here
        # instead of leaking its existence.
        conditions.append("e.department_id = %s")
        params.append(int(department_value))

    role_value = request.args.get('role', '')
    if role_value:
        role_value = role_value.strip()
        if not role_value or len(role_value) > 100:
            return jsonify({'success': False, 'message': 'Role must contain 1 to 100 characters.'}), 400
        # Business role is employees.designation; LOWER() comparison follows
        # the existing project convention (departments/chatbot lookups).
        conditions.append("LOWER(e.designation) = LOWER(%s)")
        params.append(role_value)

    search_value = (request.args.get('search', '') or '').strip()
    if search_value:
        if len(search_value) > 100:
            return jsonify({'success': False, 'message': 'Search must contain at most 100 characters.'}), 400
        # Escape SQL LIKE wildcards so user input stays data: backslash first,
        # then % and _, matching MySQL's default LIKE escape character.
        like_pattern = '%' + search_value.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
        search_parts = [
            "CONCAT(e.first_name, ' ', e.last_name) LIKE %s",
            "e.email LIKE %s",
            "e.designation LIKE %s",
        ]
        search_params = [like_pattern, like_pattern, like_pattern]
        # Numeric terms additionally match an exact tenant-local employee number; arbitrary
        # text is never interpreted as an ID.
        if search_value.isdigit():
            search_parts.append("e.employee_number = %s")
            search_params.append(int(search_value))
        conditions.append("(" + " OR ".join(search_parts) + ")")
        params.extend(search_params)

    where_clause = " AND ".join(conditions)

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # Total count reflects every filter so pagination operates on the filtered set
    cursor.execute("SELECT COUNT(*) AS total FROM employees e WHERE " + where_clause, tuple(params))
    total = cursor.fetchone()['total']

    cursor.execute("""
        SELECT e.id, e.employee_number, e.first_name, e.last_name, e.email, e.phone,
               e.department, e.designation, e.basic_salary, e.status,
               CASE WHEN """ + APPROVED_LEAVE_TODAY_SQL + """
                    THEN 'On Leave' ELSE e.status END AS effective_status,
               e.joining_date, e.hra, e.allowances, e.deductions, 
               e.employment_type, e.profile_picture, COALESCE(NULLIF(e.designation, ''), CASE WHEN c.role='EMPLOYEE' THEN 'Employee' WHEN c.role IS NOT NULL THEN 'Admin' END) AS role
        FROM employees e
        LEFT JOIN tenant_memberships c ON e.id = c.employee_id AND e.tenant_id=c.tenant_id
        WHERE """ + where_clause + """
        """ + order_clause + """
        LIMIT %s OFFSET %s
    """, (today_local(),) + tuple(params) + (page_size, offset))
    emps = cursor.fetchall()
    close_safely(cursor, conn)
    
    from serializers.employee_serializer import can_view_financials
    transformed_emps = []
    for emp in emps:
        show_salary = can_view_financials(emp['id'])
        salary_val = float(emp['basic_salary'] or 0) if show_salary else 0.0
        transformed_emps.append({
            'id': emp['id'],
            'employeeNumber': emp.get('employee_number') or emp['id'],
            'name': f"{emp['first_name']} {emp['last_name']}".strip(),
            'firstName': emp['first_name'],
            'lastName': emp['last_name'],
            'employeeId': str(emp['id']),
            'email': emp['email'],
            'phone': emp['phone'] or '',
            'department': emp['department'] or 'General',
            'role': emp['role'] or emp['designation'] or 'Employee',
            'designation': emp['designation'],
            # Payroll Processing consumes this directory endpoint; non-payroll roles
            # receive masked/zeroed salary values (F-01).
            'basic_salary': salary_val,
            'basicSalary': salary_val,
            'joiningDate': emp['joining_date'].isoformat() if isinstance(emp['joining_date'], (datetime.date, datetime.datetime)) else emp['joining_date'],
            'status': emp.get('effective_status') or emp['status'] or 'Active',
            'profile_picture': emp['profile_picture']
        })
    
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
        SELECT e.*,
               CASE WHEN """ + APPROVED_LEAVE_TODAY_SQL + """
                    THEN 'On Leave' ELSE e.status END AS effective_status,
               COALESCE(NULLIF(e.designation, ''), CASE WHEN c.role='EMPLOYEE' THEN 'Employee' WHEN c.role IS NOT NULL THEN 'Admin' END) AS role
        FROM employees e
        LEFT JOIN tenant_memberships c ON e.id = c.employee_id AND e.tenant_id=c.tenant_id
        WHERE e.id = %s AND e.tenant_id = %s
    """, (today_local(), id, g.tenant_id))
    emp = cursor.fetchone()
    close_safely(cursor, conn)
    
    if emp:
        from decimal import Decimal
        # Helper function to convert Decimal to float
        def safe_float(v, d=0):
            if v is None: return d
            return float(v) if isinstance(v, Decimal) else v
            
        # Decrypt sensitive fields if encrypted representation exists
        for plain_field, enc_col in (
            ('bank_account', 'bank_account_encrypted'),
            ('bank_ifsc', 'bank_ifsc_encrypted'),
            ('bank_holder', 'bank_holder_encrypted'),
            ('pan', 'pan_encrypted'),
            ('basic_salary', 'basic_salary_encrypted'),
        ):
            if emp.get(enc_col):
                dec = crypto_service.decrypt(emp[enc_col], g.tenant_id, emp['id'], plain_field)
                if dec is not None:
                    emp[plain_field] = dec

        can_view_financials = (
            getattr(g, 'user_role', '') in ('PLATFORM_SUPER_ADMIN', 'COMPANY_ADMIN', 'PAYROLL_MANAGER')
            or has_permission('payroll.manage')
            or (getattr(g, 'employee_id', None) == id)
        )

        transformed_emp = {k: float(v) if isinstance(v, Decimal) else v for k, v in emp.items()}
        transformed_emp['status'] = emp.get('effective_status') or emp.get('status') or 'Active'
        transformed_emp['role'] = emp.get('role') or emp.get('designation') or 'Employee'
        
        # Masked values for safe UI display
        transformed_emp['bank_account_masked'] = mask_bank_account(emp.get('bank_account'))
        transformed_emp['bank_ifsc_masked'] = mask_ifsc(emp.get('bank_ifsc'))
        transformed_emp['pan_masked'] = mask_pan(emp.get('pan'))

        if not can_view_financials:
            transformed_emp['bank_account'] = mask_bank_account(emp.get('bank_account'))
            transformed_emp['bank_ifsc'] = mask_ifsc(emp.get('bank_ifsc'))
            if 'pan' in transformed_emp:
                transformed_emp['pan'] = mask_pan(emp.get('pan'))
            transformed_emp['salary'] = 0.0
            transformed_emp['basic_salary'] = 0.0
        else:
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
        SELECT e.*, COALESCE(NULLIF(e.designation, ''), CASE WHEN c.role='EMPLOYEE' THEN 'Employee' WHEN c.role IS NOT NULL THEN 'Admin' END) AS role
        FROM employees e
        LEFT JOIN tenant_memberships c ON e.id = c.employee_id AND e.tenant_id=c.tenant_id
        WHERE e.email = %s AND e.tenant_id = %s
    """, (email, g.tenant_id))
    emp = cursor.fetchone()
    close_safely(cursor, conn)
    if emp:
        # Decrypt sensitive fields if encrypted representation exists
        for plain_field, enc_col in (
            ('bank_account', 'bank_account_encrypted'),
            ('bank_ifsc', 'bank_ifsc_encrypted'),
            ('bank_holder', 'bank_holder_encrypted'),
            ('pan', 'pan_encrypted'),
            ('basic_salary', 'basic_salary_encrypted'),
        ):
            if emp.get(enc_col):
                dec = crypto_service.decrypt(emp[enc_col], g.tenant_id, emp['id'], plain_field)
                if dec is not None:
                    emp[plain_field] = dec

        can_view_financials = (
            getattr(g, 'user_role', '') in ('PLATFORM_SUPER_ADMIN', 'COMPANY_ADMIN', 'PAYROLL_MANAGER')
            or has_permission('payroll.manage')
            or (getattr(g, 'employee_id', None) == emp['id'])
        )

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

        # Masked values for safe UI display
        transformed_emp['bank_account_masked'] = mask_bank_account(emp.get('bank_account'))
        transformed_emp['bank_ifsc_masked'] = mask_ifsc(emp.get('bank_ifsc'))
        transformed_emp['pan_masked'] = mask_pan(emp.get('pan'))

        if not can_view_financials:
            transformed_emp['bank_account'] = mask_bank_account(emp.get('bank_account'))
            transformed_emp['bank_ifsc'] = mask_ifsc(emp.get('bank_ifsc'))
            if 'pan' in transformed_emp:
                transformed_emp['pan'] = mask_pan(emp.get('pan'))
            transformed_emp['salary'] = 0.0
            transformed_emp['basic_salary'] = 0.0
        else:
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
@require_permission("employee.create")
def create_employee():
    data = request.get_json(silent=True) or {}
    try:
        validated = validate_employee_payload(data, require_identity=True)
    except ValidationError as error:
        return jsonify(success=False, message=str(error)), 400
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    try:
        # Validate required fields - accept camelCase or snake_case
        first_name = validated['first_name']
        last_name = validated['last_name']
        email = validated['email']
        
        # Clean and validate data with proper types
        phone = validated.get('phone', '')
        department_id = data.get('department_id', data.get('departmentId'))
        department = validated.get('department', '')
        if department_id is not None:
            if type(department_id) is not int:
                return jsonify(success=False, message='Invalid department.'), 400
            cursor.execute("SELECT id,name FROM departments WHERE id=%s AND tenant_id=%s AND is_active=TRUE", (department_id, g.tenant_id))
            selected_department = cursor.fetchone()
            if not selected_department:
                return jsonify(success=False, message='Department not found or inactive.'), 400
            department, department_id = selected_department['name'], selected_department['id']
        elif department:
            cursor.execute("SELECT id,name FROM departments WHERE tenant_id=%s AND LOWER(name)=LOWER(%s) AND is_active=TRUE", (g.tenant_id, department))
            selected_department = cursor.fetchone()
            if not selected_department:
                return jsonify(success=False, message='Select an active department.'), 400
            department, department_id = selected_department['name'], selected_department['id']
        else:
            department, department_id = 'General', None
        designation = validated.get('designation', 'Employee')
        
        # Convert numeric fields properly
        basic_salary = validated.get('basic_salary', 0.0)
        hra = validated.get('hra', 0.0)
        allowances = validated.get('allowances', 0.0)
        deductions = validated.get('deductions', 0.0)
        
        status = str(data.get('status', 'Active')).strip() if data.get('status') else 'Active'
        joining_date_raw = data.get('joiningDate', data.get('joining_date')) if data.get('joiningDate') or data.get('joining_date') else None
        
        # Robust date parsing for joining_date
        joining_date = joining_date_raw
        if joining_date_raw:
            try:
                from dateutil import parser
                dt = parser.parse(str(joining_date_raw))
                joining_date = dt.strftime('%Y-%m-%d')
            except Exception:
                joining_date = joining_date_raw

        employment_type = validated.get('employment_type', 'Full-time')
        
        employee_number = next_employee_number(cursor, g.tenant_id)
        query = """
            INSERT INTO employees (
                tenant_id, first_name, last_name, email, phone, department, department_id, designation, basic_salary, status, joining_date,
                hra, allowances, deductions, employment_type
                , employee_number
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        
        values = (
            g.tenant_id, first_name, last_name, email, phone, department, department_id, designation,
            basic_salary, status, joining_date, hra, allowances, deductions, employment_type, employee_number
        )
        
        cursor.execute(query, values)
        new_id = cursor.lastrowid
        if basic_salary:
            enc_salary = crypto_service.encrypt(basic_salary, tenant_id=g.tenant_id, record_id=new_id, field_name='basic_salary')
            cursor.execute("UPDATE employees SET basic_salary_encrypted=%s WHERE id=%s AND tenant_id=%s", (enc_salary, new_id, g.tenant_id))
        base_user = generated_username(first_name, new_id)
        activation_token = secrets.token_urlsafe(32)
        hashed_pw = hash_password(secrets.token_urlsafe(32))
        cursor.execute("""
            INSERT INTO users (tenant_id, employee_id,username,email,password_hash,role,account_status)
            VALUES (%s,%s,%s,%s,%s,'Employee','Suspended')
        """, (g.tenant_id, new_id, base_user, email, hashed_pw))
        user_id = cursor.lastrowid
        cursor.execute("""
            INSERT INTO employee_credentials (tenant_id,employee_id,username,password,role,account_status)
            VALUES (%s,%s,%s,%s,'Employee','Suspended')
        """, (g.tenant_id, new_id, base_user, hashed_pw))
        cursor.execute("""
            INSERT INTO tenant_memberships (tenant_id,user_id,employee_id,role,status)
            VALUES (%s,%s,%s,'EMPLOYEE','ACTIVATION_REQUIRED')
        """, (g.tenant_id, user_id, new_id))
        cursor.execute("""
            INSERT INTO account_activation_tokens (user_id,token_hash,expires_at)
            VALUES (%s,%s,DATE_ADD(CURRENT_TIMESTAMP, INTERVAL 24 HOUR))
        """, (user_id, hashlib.sha256(activation_token.encode()).hexdigest()))
        token_id = cursor.lastrowid
        # All required reads happen before the single business commit.
        cursor.execute('SELECT * FROM employees WHERE id=%s AND tenant_id=%s', (new_id,g.tenant_id))
        emp = cursor.fetchone()
        transformed = {'id':new_id, 'firstName':emp['first_name'], 'lastName':emp['last_name'],
                       'employeeId':str(new_id), 'email':emp['email'], 'phone':emp['phone'] or '',
                       'department':emp['department'], 'role':emp['designation'],
                       'designation':emp['designation'], 'joiningDate':emp['joining_date'], 'status':emp['status']}
        conn.commit()
    except Exception as error:
        conn.rollback()
        duplicate = isinstance(error, mysql.connector.Error) and error.errno == 1062
        invalid_data = isinstance(error, mysql.connector.DataError)
        if duplicate:
            return jsonify(success=False, message='Account or employee already exists.'), 409
        if invalid_data:
            return jsonify(success=False, message='One or more values exceed the supported format or length.'), 400
        return jsonify(success=False, message='Employee provisioning failed.'), 500
    finally:
        from services.audit_service import close_safely
        close_safely(cursor, conn)

    from services.activation_delivery import deliver_activation
    delivery = deliver_activation(email, activation_token, token_id)
    write_audit('employee.create', 'employee', new_id)
    message = 'Employee created; activation email sent.' if delivery['activation_email_sent'] else 'Employee created; activation email was not sent. Retry from Credentials.'
    return jsonify(success=True, data=transformed, message=message, user_id=user_id,
                   credentials={'username':base_user, 'note':'Activation required.'}, **delivery), 201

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
        raw = request.get_json(silent=True) or {}
        if not isinstance(raw, dict):
            return jsonify({'success': False, 'message': 'Expected an object'}), 400
        data = normalize_update_fields(raw)
        allowed = (ADMIN_UPDATE_FIELDS | {'department_id'}) if has_permission('employee.update') else SELF_UPDATE_FIELDS
        # Reject forbidden fields before parsing or validating their values.
        # Besides being clearer, this prevents validation details for
        # privileged fields from being exposed to ordinary employees.
        requested_fields = set(data)
        if requested_fields - allowed:
            return jsonify({'success': False, 'message': 'One or more fields are not permitted'}), 403
        try:
            data.update(validate_employee_payload(data))
        except ValidationError as error:
            return jsonify({'success': False, 'message': str(error)}), 400
        department_id = data.pop('department_id', data.pop('departmentId', raw.get('departmentId')))
        # Authorize the requested field before resolving a department.  This
        # avoids leaking validation details to an employee who is not allowed
        # to change their department.
        if department_id is not None and 'department_id' not in allowed:
            return jsonify({'success': False, 'message': 'One or more fields are not permitted'}), 403
        if 'department' in data and 'department' not in allowed:
            return jsonify({'success': False, 'message': 'One or more fields are not permitted'}), 403
        if department_id is not None:
            if type(department_id) is not int:
                return jsonify(success=False, message='Invalid department.'), 400
            cursor.execute("SELECT id,name FROM departments WHERE id=%s AND tenant_id=%s AND is_active=TRUE", (department_id, g.tenant_id))
            selected_department = cursor.fetchone()
            if not selected_department:
                return jsonify(success=False, message='Department not found or inactive.'), 400
            data['department_id'] = selected_department['id']
            data['department'] = selected_department['name']
        elif 'department' in data:
            cursor.execute("SELECT id,name FROM departments WHERE tenant_id=%s AND LOWER(name)=LOWER(%s) AND is_active=TRUE", (g.tenant_id, str(data['department']).strip()))
            selected_department = cursor.fetchone()
            if not selected_department:
                return jsonify(success=False, message='Select an active department.'), 400
            data['department_id'] = selected_department['id']
            data['department'] = selected_department['name']
        if 'role' in data and not has_permission('tenant.settings.update'):
            return jsonify({'success': False, 'message': 'Role management is not permitted'}), 403

        cursor.execute("""
            SELECT u.id AS user_id, tm.role AS tenant_role
            FROM employees e
            LEFT JOIN users u ON u.employee_id = e.id
            LEFT JOIN tenant_memberships tm ON tm.user_id = u.id AND tm.tenant_id = e.tenant_id
            WHERE e.id=%s AND e.tenant_id=%s
        """, (id, g.tenant_id))
        target_info = cursor.fetchone()
        if not target_info:
            return jsonify({'success': False, 'message': 'Not found'}), 404

        target_role = target_info.get('tenant_role')
        is_admin = target_role in ('PLATFORM_SUPER_ADMIN', 'COMPANY_ADMIN', 'HR_ADMIN')
        security_fields = {'email', 'username', 'role'}
        provided_security_fields = set(data.keys()).intersection(security_fields)
        protected_admin_status = is_admin and 'status' in data
        if (provided_security_fields or protected_admin_status) and not has_permission('tenant.settings.update'):
            message = 'Cannot mutate administrator identity' if is_admin else 'Cannot mutate account identity fields'
            return jsonify({'success': False, 'message': message}), 403

        roles = {'Admin': 'COMPANY_ADMIN', 'Administrator': 'COMPANY_ADMIN', 'COMPANY_ADMIN': 'COMPANY_ADMIN', 'HR_ADMIN': 'HR_ADMIN', 'Employee': 'EMPLOYEE', 'EMPLOYEE': 'EMPLOYEE'}
        if data.get('role') and data['role'] not in roles:
            return jsonify({'success': False, 'message': 'Invalid role'}), 400
        if 'status' in data and data['status'] not in ('Active', 'Inactive', 'Suspended', 'Terminated', 'Resigned', 'On Leave'):
            return jsonify({'success': False, 'message': 'Invalid employment status'}), 400

        # 1. Pre-define all necessary variables to avoid NameError
        email_val = data.get('email')
        role_val = data.get('role') if has_permission("tenant.settings.update") else None
        username_val = data.get('username')
        
        # 1b. Tenant-scoped identity uniqueness: work emails and usernames are
        # unique per workspace, so the same address may exist in other tenants.
        if email_val or username_val:
            cursor.execute(
                "SELECT u.id FROM users u WHERE u.tenant_id = %s AND u.employee_id <> %s "
                "AND (LOWER(u.email) = LOWER(%s) OR LOWER(u.username) = LOWER(%s))",
                (g.tenant_id, id, email_val or '', username_val or ''))
            if cursor.fetchone():
                return jsonify({'success': False, 'message': 'Email or username already in use in this workspace'}), 409

        # 2. Update Employee Table
        fields = [
            'first_name', 'last_name', 'email', 'phone', 'department', 'department_id', 'designation',
            'basic_salary', 'hra', 'allowances', 'deductions', 'joining_date',
            'employment_type', 'status', 'dob', 'gender', 'blood_group', 'marital_status',
            'nationality', 'personal_email', 'alt_phone', 'emergency_contact',
            'address_line1', 'address_line2', 'city', 'state', 'pincode', 'country',
            'bank_holder', 'bank_name', 'bank_account', 'bank_ifsc', 'bank_branch',
            'account_type', 'pf_deduction', 'tds', 'work_location', 'shift',
            'work_days', 'weekly_off', 'upi_id'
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
            except Exception:
                return val # Fallback to original
        
        for f in fields:
            camel = ''.join(x.capitalize() for x in f.split('_'))
            camel = camel[0].lower() + camel[1:]
            val = data.get(f) if data.get(f) is not None else data.get(camel)
            
            if f == 'basic_salary' and val is None:
                val = data.get('salary')
                
            # Prevent overwriting real encrypted values with masked strings
            if isinstance(val, str) and ('•' in val or '••••' in val):
                continue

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
                # Automatically maintain synchronized AES-256-GCM envelope encryption
                if f in ('bank_account', 'bank_ifsc', 'bank_holder', 'basic_salary'):
                    enc_val = crypto_service.encrypt(val, tenant_id=g.tenant_id, record_id=id, field_name=f)
                    update_parts.append(f"{f}_encrypted=%s")
                    values.append(enc_val)
        
        if update_parts:
            query = f"UPDATE employees SET {', '.join(update_parts)} WHERE id=%s AND tenant_id=%s"
            values.extend((id, g.tenant_id))
            cursor.execute(query, values)
            
        # 3. Update Users Table
        if role_val or email_val or username_val:
            user_updates = []
            user_params = []
            if role_val:
                mapped_role = 'Employee' if roles[role_val] == 'EMPLOYEE' else 'Admin'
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
                cursor.execute(user_query, tuple(user_params))

                # N2: Identity change revokes old sessions
                if target_info.get('user_id') and (email_val or username_val):
                    revoke_user_sessions(cursor, target_info['user_id'], 'identity_change_revocation')
                
        if role_val:
            cursor.execute("UPDATE tenant_memberships SET role=%s WHERE employee_id=%s AND tenant_id=%s", (roles[role_val], id, g.tenant_id))
        if data.get('status') and data['status'] != 'Active':
            cursor.execute("UPDATE tenant_memberships SET status='SUSPENDED' WHERE employee_id=%s AND tenant_id=%s", (id, g.tenant_id))
            cursor.execute("UPDATE users SET account_status='Suspended' WHERE employee_id=%s", (id,))
        
        if target_info.get('user_id'):
            cursor.execute("UPDATE employee_credentials ec JOIN users u ON u.employee_id=ec.employee_id SET ec.username=u.username, ec.password=u.password_hash, ec.role=u.role, ec.account_status=u.account_status WHERE u.id=%s", (target_info['user_id'],))
        # 4. Fetch Result
        cursor.execute("SELECT * FROM employees WHERE id = %s AND tenant_id=%s", (id, g.tenant_id))
        updated_emp = cursor.fetchone()


        from decimal import Decimal
        transformed_emp = {
            key: float(value) if isinstance(value, Decimal) else value
            for key, value in updated_emp.items()
        }
        transformed_emp['salary'] = transformed_emp.get('basic_salary') or 0
        conn.commit()
        write_audit('employee.update', 'employee', id, new_values=data)

        return jsonify({
            'success': True, 
            'message': 'Employee updated successfully',
            'data': transformed_emp
        })
        
    except Exception:
        if conn: conn.rollback()
        logging.getLogger(__name__).exception('employee_update_failed')
        return jsonify({'success': False, 'message': 'Employee update could not be completed. Please review the submitted values.'}), 400

    finally:
        close_safely(cursor, conn)

@employees_bp.route('/<int:id>', methods=['DELETE'])
@require_permission("employee.delete")
def delete_employee(id):
    """Deactivate the worker and access, retaining all employment history."""
    conn = get_db_connection(); cursor = conn.cursor()
    try:
        cursor.execute("SELECT id FROM employees WHERE id = %s AND tenant_id=%s FOR UPDATE", (id, g.tenant_id))
        if not cursor.fetchone():
            return jsonify({'success': False, 'message': 'Employee not found'}), 404
        cursor.execute("UPDATE employees SET status='Terminated' WHERE id=%s AND tenant_id=%s", (id, g.tenant_id))
        cursor.execute("UPDATE tenant_memberships SET status='SUSPENDED' WHERE employee_id=%s AND tenant_id=%s", (id, g.tenant_id))
        cursor.execute("UPDATE users SET account_status='Suspended' WHERE employee_id=%s", (id,))
        cursor.execute("UPDATE employee_credentials SET account_status='Suspended' WHERE employee_id=%s", (id,))
        cursor.execute("DELETE rt FROM refresh_tokens rt JOIN users u ON u.id=rt.user_id WHERE u.employee_id=%s", (id,))
        cursor.execute("UPDATE account_activation_tokens a JOIN users u ON u.id=a.user_id SET a.used_at=CURRENT_TIMESTAMP WHERE u.employee_id=%s AND a.used_at IS NULL", (id,))
        conn.commit()
        write_audit('employee.deactivate', 'employee', id)
        return jsonify({'success': True, 'message': 'Employee deactivated. Historical records are retained.'})
    except Exception:
        conn.rollback()
        raise
    finally:
        close_safely(cursor, conn)


# --- DASHBOARD STATS ---
@employees_bp.route('/stats', methods=['GET'])
@require_permission("reports.read")
def get_stats():
    """Get employment-status statistics for employee management cards.

    ``active`` means an employee whose employment status is Active and who is
    not covered by an approved leave request today. It deliberately does not
    mean that the employee has checked in today; attendance is reported by the
    attendance summary endpoints.
    """
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        today = today_local()
        month_start = today.replace(day=1)
        next_month = (month_start.replace(day=28) + datetime.timedelta(days=4)).replace(day=1)

        cursor.execute("""
            SELECT
                COUNT(*) AS total,
                COALESCE(SUM(CASE
                    WHEN LOWER(TRIM(e.status)) = 'active'
                     AND NOT EXISTS (
                        SELECT 1 FROM leave_requests l
                        WHERE l.tenant_id = e.tenant_id
                          AND l.employee_id = e.id
                          AND LOWER(TRIM(l.status)) = 'approved'
                          AND %s BETWEEN l.start_date AND l.end_date
                     ) THEN 1 ELSE 0 END), 0) AS active,
                COALESCE(SUM(CASE
                    WHEN LOWER(TRIM(e.status)) = 'inactive' THEN 1 ELSE 0 END), 0) AS inactive,
                COALESCE(SUM(CASE
                    WHEN LOWER(TRIM(e.status)) = 'on leave'
                      OR EXISTS (
                        SELECT 1 FROM leave_requests l
                        WHERE l.tenant_id = e.tenant_id
                          AND l.employee_id = e.id
                          AND LOWER(TRIM(l.status)) = 'approved'
                          AND %s BETWEEN l.start_date AND l.end_date
                      ) THEN 1 ELSE 0 END), 0) AS on_leave,
                COALESCE(SUM(CASE
                    WHEN e.joining_date >= %s AND e.joining_date < %s
                    THEN 1 ELSE 0 END), 0) AS new_this_month
            FROM employees e
            WHERE e.tenant_id = %s
              AND LOWER(TRIM(e.status)) != 'terminated'
        """, (today, today, month_start, next_month, g.tenant_id))
        counts = cursor.fetchone() or {}

        cursor.execute("SELECT COUNT(DISTINCT employee_id) as wfh FROM attendance WHERE date=%s AND tenant_id=%s AND LOWER(TRIM(status))='wfh'", (today, g.tenant_id))
        wfh = (cursor.fetchone() or {}).get('wfh') or 0

        cursor.execute("SELECT SUM(net_salary) as pending FROM payments WHERE tenant_id=%s AND status='Pending'", (g.tenant_id,))
        pending_result = cursor.fetchone()
        pending_salary = float(pending_result['pending']) if pending_result and pending_result['pending'] else 0.0

        return jsonify({
            'success': True,
            'data': {
                'total': int(counts.get('total') or 0),
                'active': int(counts.get('active') or 0),
                'inactive': int(counts.get('inactive') or 0),
                'on_leave': int(counts.get('on_leave') or 0),
                'new_this_month': int(counts.get('new_this_month') or 0),
                'wfh': int(wfh),
                'pending_salary': pending_salary,
            }
        })
    except Exception:
        logging.getLogger(__name__).exception('employee_stats_failed')
        return jsonify({
            'success': True,  # Return empty stats instead of error to keep dashboard stable
            'data': {
                'total': 0,
                'active': 0,
                'inactive': 0,
                'on_leave': 0,
                'new_this_month': 0,
                'wfh': 0,
                'pending_salary': 0.0
            }
        })
    finally:
        close_safely(cursor, conn)
@employees_bp.route('/update-password', methods=['POST'])
def update_password():
    data = request.json
    user_id = g.user_id
    current_password = data.get('current_password')
    new_password = data.get('new_password')
    
    if not current_password or not new_password or not valid_password(new_password):
        return jsonify({'success': False, 'message': 'Missing required fields'}), 400
        
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    try:
        # 1. Fetch user to verify current password
        cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
        user_record = cursor.fetchone()
        
        if not user_record:
            return jsonify({'success': False, 'message': 'User not found'}), 404
            
        # 2. Verify current password
        if not verify_password(current_password, user_record['password_hash']):
            return jsonify({'success': False, 'message': 'Incorrect current password'}), 401
            
        # 3. Hash new password
        new_password_hash = hash_password(new_password)
        
        # 4. Update password in both tables
        cursor.execute("UPDATE users SET password_hash = %s, password_set_at=CURRENT_TIMESTAMP WHERE id = %s", (new_password_hash, user_id))
        cursor.execute("UPDATE employee_credentials SET password = %s WHERE employee_id = %s", (new_password_hash, user_record['employee_id']))
        
        revoke_user_sessions(cursor, user_id, 'password_event_global_revocation')
        conn.commit()
        return jsonify({'success': True, 'message': 'Password updated successfully'})
        
    except Exception:
        conn.rollback()
        logging.getLogger(__name__).exception('employee_password_update_failed')
        return jsonify({'success': False, 'message': 'Password update could not be completed. Please try again.'}), 500
    finally:
        close_safely(cursor, conn)

import os
from werkzeug.utils import secure_filename

PROFILE_UPLOAD_FOLDER = os.path.abspath(os.environ.get(
    'PROFILE_PICTURE_ROOT',
    os.path.join(os.path.dirname(__file__), '..', 'private_uploads', 'profile_pictures')
))
os.makedirs(PROFILE_UPLOAD_FOLDER, exist_ok=True)

from io import BytesIO
from flask import send_file
from services.profile_images import normalize_image
import uuid


@employees_bp.route('/<int:id>/profile-picture', methods=['POST'])
def upload_profile_picture(id):
    if not can_access_employee(id, "employee.self.update", "employee.update"):
        return jsonify({'success': False, 'message': 'Not found'}), 404
    file = request.files.get('file')
    if not file or not file.filename:
        return jsonify({'success': False, 'message': 'Image required'}), 400
    try:
        content = normalize_image(file.stream, file.filename)
    except OverflowError as error:
        return jsonify({'success': False, 'message': str(error)}), 413
    except ValueError as error:
        return jsonify({'success': False, 'message': str(error)}), 400
    conn = get_db_connection(); cursor = conn.cursor(dictionary=True)
    path = None
    try:
        cursor.execute("SELECT id FROM employees WHERE id=%s AND tenant_id=%s", (id, g.tenant_id))
        if not cursor.fetchone():
            return jsonify({'success': False, 'message': 'Not found'}), 404
        filename = uuid.uuid4().hex + '.jpg'
        path = os.path.join(PROFILE_UPLOAD_FOLDER, filename)
        with open(path, 'xb') as output:
            output.write(content)
        cursor.execute("UPDATE employees SET profile_picture=%s WHERE id=%s AND tenant_id=%s", (filename, id, g.tenant_id))
        conn.commit()
        return jsonify({'success': True, 'filename': filename})
    except Exception:
        conn.rollback()
        if path and os.path.isfile(path): os.remove(path)
        raise
    finally:
        close_safely(cursor, conn)


@employees_bp.route('/profile-pictures/<filename>')
def serve_profile_picture(filename):
    if filename != secure_filename(filename):
        return jsonify({'success': False, 'message': 'Not found'}), 404
    conn = get_db_connection(); cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id FROM employees WHERE profile_picture=%s AND tenant_id=%s", (filename, g.tenant_id))
        employee = cursor.fetchone()
        if not employee or not can_access_employee(employee['id']):
            return jsonify({'success': False, 'message': 'Not found'}), 404
        try:
            with open(os.path.join(PROFILE_UPLOAD_FOLDER, filename), 'rb') as source:
                # Legacy uploads are also decoded; active content is never served.
                content = normalize_image(source, filename)
        except (OSError, ValueError, OverflowError):
            return jsonify({'success': False, 'message': 'Not found'}), 404
        response = send_file(BytesIO(content), mimetype='image/jpeg', download_name='profile.jpg')
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Content-Security-Policy'] = "default-src 'none'; sandbox"
        return response
    finally:
        close_safely(cursor, conn)


@employees_bp.route('/<int:id>/profile-picture', methods=['DELETE'])
def delete_profile_picture(id):
    if not can_access_employee(id, "employee.self.update", "employee.update"):
        return jsonify({'success': False, 'message': 'Not found'}), 404
    conn = get_db_connection(); cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id FROM employees WHERE id=%s AND tenant_id=%s", (id, g.tenant_id))
        if not cursor.fetchone():
            return jsonify({'success': False, 'message': 'Not found'}), 404
        cursor.execute("UPDATE employees SET profile_picture=NULL WHERE id=%s AND tenant_id=%s", (id, g.tenant_id))
        conn.commit()
        return jsonify({'success': True, 'message': 'Profile picture removed'})
    except Exception:
        conn.rollback(); raise
    finally:
        close_safely(cursor, conn)


@employees_bp.route('/<int:id>/reveal-field', methods=['POST'])
def reveal_employee_field(id):
    """Secure, audited reveal of encrypted financial/PII fields for authorized payroll administrators."""
    if not (getattr(g, 'user_role', '') in ('PLATFORM_SUPER_ADMIN', 'COMPANY_ADMIN', 'PAYROLL_MANAGER') or has_permission('payroll.manage')):
        return jsonify({'success': False, 'message': 'Forbidden'}), 403
    if not can_access_employee(id):
        return jsonify({'success': False, 'message': 'Not found'}), 404

    data = request.get_json(silent=True) or {}
    field = str(data.get('field', '')).strip().lower()
    reason = str(data.get('reason', '')).strip()

    allowed_fields = {'bank_account', 'bank_ifsc', 'bank_holder', 'pan', 'basic_salary'}
    if field not in allowed_fields:
        return jsonify({'success': False, 'message': 'Invalid field requested'}), 400

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM employees WHERE id=%s AND tenant_id=%s", (id, g.tenant_id))
        emp = cursor.fetchone()
        if not emp:
            return jsonify({'success': False, 'message': 'Employee not found'}), 404

        enc_col = f"{field}_encrypted"
        val = None
        if emp.get(enc_col):
            val = crypto_service.decrypt(emp[enc_col], g.tenant_id, id, field)
        if val is None:
            val = emp.get(field)

        write_audit("employee.field_reveal", "employee", id, metadata={"field": field, "reason": reason})
        return jsonify({'success': True, 'field': field, 'value': str(val) if val is not None else ""})
    finally:
        close_safely(cursor, conn)

