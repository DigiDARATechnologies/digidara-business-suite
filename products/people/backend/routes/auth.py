from flask import Blueprint, request, jsonify, g
import bcrypt
import jwt
import datetime
import os
import secrets
import hashlib
from db import get_db_connection
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from middleware.auth import require_admin
from authorization import require_permission
from config import Config
from services.audit_service import write_audit

auth_bp = Blueprint('auth', __name__)

# Rate limiter for login — 5 attempts per minute per IP
_limiter = Limiter(key_func=get_remote_address, storage_uri="memory://")

def _get_secret():
    return Config.JWT_SECRET

# ─── Login ────────────────────────────────────────────────────────────────────
@auth_bp.route('/login', methods=['POST'])
@_limiter.limit("10 per minute")
def login():
    try:
        data = request.get_json()
        if not data:
            return jsonify({"error": "Invalid request format. Please send JSON data."}), 400

        email    = data.get('email', '').strip()
        password = data.get('password', '')

        if not email or not password:
            return jsonify({"error": "Email and password are required"}), 400

        conn = get_db_connection()
        if not conn:
            return jsonify({"error": "Database error"}), 500

        try:
            cursor = conn.cursor(dictionary=True)
            query  = "SELECT * FROM users WHERE LOWER(email) = LOWER(%s) OR LOWER(username) = LOWER(%s)"
            params = [email, email]

            if email.isdigit():
                query += " OR employee_id = %s"
                params.append(int(email))

            cursor.execute(query, tuple(params))
            user = cursor.fetchone()

            if not user:
                print(f"DEBUG: Login failed - User not found for: {email}")
                write_audit("auth.login.failure", "session", result="FAILURE", metadata={"reason": "invalid_credentials"})
                # Generic message to avoid user enumeration
                return jsonify({"error": "Invalid credentials. Please try again."}), 401

            if user['account_status'] != 'Active':
                print(f"DEBUG: Login failed - Account {email} is {user['account_status']}")
                return jsonify({"error": "This account has been suspended. Contact admin."}), 403

            if not bcrypt.checkpw(password.encode('utf-8'), user['password_hash'].encode('utf-8')):
                print(f"DEBUG: Login failed - Password mismatch for: {email}")
                write_audit("auth.login.failure", "session", result="FAILURE", metadata={"reason": "invalid_credentials"})
                return jsonify({"error": "Invalid credentials. Please try again."}), 401

            print(f"DEBUG: Login success for: {email}")
            role          = str(user['role']).strip()
            print(f"LOGIN USER ROLE (from DB): {role}")
            redirect_path = "/dashboard" if role.lower() == "admin" else "/employee/dashboard"
            
            cursor.execute("""
                SELECT tm.id, tm.role, tm.tenant_id, tm.employee_id, t.status AS tenant_status
                FROM tenant_memberships tm JOIN tenants t ON t.id=tm.tenant_id
                WHERE tm.user_id=%s AND tm.status='ACTIVE' AND t.status='ACTIVE'
                ORDER BY tm.id ASC LIMIT 2
            """, (user['id'],))
            memberships = cursor.fetchall()
            if len(memberships) != 1:
                return jsonify({"error": "A single active tenant membership is required. Contact an administrator."}), 403
            membership = memberships[0]
            role = membership['role']
            redirect_path = "/dashboard" if role in ('COMPANY_ADMIN', 'HR_ADMIN', 'PLATFORM_SUPER_ADMIN') else "/employee/dashboard"
            response_role = "Administrator" if role in ('COMPANY_ADMIN', 'HR_ADMIN', 'PLATFORM_SUPER_ADMIN') else "Employee"
            payload = {
                    "user_id":     user['id'],
                    "membership_id": membership['id'],
                    "employee_id": membership['employee_id'],
                    "email":       user['email'],
                    "exp":         datetime.datetime.utcnow() + datetime.timedelta(hours=1),
                    "iat":         datetime.datetime.utcnow(),
            }

            token = jwt.encode(
                payload,
                _get_secret(),
                algorithm="HS256"
            )

            # Generate Refresh Token (7 days)
            refresh_token = secrets.token_hex(64)
            rt_expiry = datetime.datetime.utcnow() + datetime.timedelta(days=7)
            
            cursor.execute("""
                INSERT INTO refresh_tokens (user_id, token, expires_at)
                VALUES (%s, %s, %s)
            """, (user['id'], refresh_token, rt_expiry))
            conn.commit()

            cursor.execute("UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE id = %s", (user['id'],))
            conn.commit()

            # Fetch employee's real name and profile picture for personalized greeting
            full_name = user['username']
            profile_picture = None
            department = None
            if user.get('employee_id'):
                cursor.execute("SELECT first_name, last_name, profile_picture, department FROM employees WHERE id = %s", (user['employee_id'],))
                emp = cursor.fetchone()
                if emp:
                    profile_picture = emp.get('profile_picture')
                    department = emp.get('department')
                    if emp.get('first_name'):
                        full_name = f"{emp['first_name']} {emp.get('last_name', '')}".strip()

            return jsonify({
                "token":          token,
                "refresh_token":  refresh_token,
                "role":           response_role,
                "redirect":       redirect_path,
                "user": {
                    "id":          user['id'],
                    "employee_id": user['employee_id'],
                    "username":    user['username'],
                    "email":       user['email'],
                    "role":        response_role,
                    "name":        full_name,
                    "profile_picture": profile_picture,
                    "department":  department
                }
            }), 200

        except Exception as e:
            print(f"Error during login: {e}")
            return jsonify({"error": "Internal server error"}), 500
        finally:
            if 'cursor' in locals() and cursor:
                cursor.close()
            if conn:
                conn.close()

    except Exception as e:
        print(f"Critical error in login route: {e}")
        return jsonify({"error": "Internal server error"}), 500


@auth_bp.route('/refresh-token', methods=['POST'])
def refresh_token():
    """Endpoint to exchange a refresh token for a new access token"""
    data     = request.get_json() or {}
    rt_value = data.get('refresh_token')
    
    if not rt_value:
        return jsonify({"success": False, "error": "Refresh token required"}), 400
        
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        # Validate refresh token and ensure it's not expired
        cursor.execute("""
            SELECT rt.*, u.id as user_id, u.email, u.role, u.employee_id 
            FROM refresh_tokens rt
            JOIN users u ON rt.user_id = u.id
            WHERE rt.token = %s AND rt.expires_at > CURRENT_TIMESTAMP
        """, (rt_value,))
        record = cursor.fetchone()
        
        if not record:
            return jsonify({
                "success": False, 
                "error": "Session expired or invalid. Please login again.",
                "code": "REFRESH_EXPIRED"
            }), 401
            
        # Generate new Access Token (1 hour)
        payload = {
            "user_id":     record['user_id'],
            "employee_id": record['employee_id'],
            "email":       record['email'],
            "role":        record['role'],
            "exp":         datetime.datetime.utcnow() + datetime.timedelta(hours=1),
            "iat":         datetime.datetime.utcnow(),
        }
        new_access_token = jwt.encode(payload, _get_secret(), algorithm="HS256")
        
        return jsonify({
            "success": True,
            "token":   new_access_token
        }), 200
    except Exception as e:
        print(f"Error refreshing token: {e}")
        return jsonify({"success": False, "error": "Server error during token refresh"}), 500
    finally:
        cursor.close()
        conn.close()

@auth_bp.route('/logout', methods=['POST'])
def logout():
    """Endpoint to invalidate a refresh token on logout"""
    data     = request.get_json() or {}
    rt_value = data.get('refresh_token')
    
    if rt_value:
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("DELETE FROM refresh_tokens WHERE token = %s", (rt_value,))
            conn.commit()
        except Exception as e:
            print(f"Error during logout token deletion: {e}")
        finally:
            cursor.close()
            conn.close()
        
    return jsonify({"success": True, "message": "Logged out successfully"}), 200


@auth_bp.route('/activate-account', methods=['POST'])
@_limiter.limit("10 per hour")
def activate_account():
    data = request.get_json(silent=True) or {}
    token = str(data.get('token', ''))
    password = str(data.get('password', ''))
    if not token or len(password) < 8:
        return jsonify({"success": False, "message": "A valid token and password of at least 8 characters are required"}), 400
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    conn = get_db_connection(); cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT a.id, a.user_id FROM account_activation_tokens a
            WHERE a.token_hash=%s AND a.used_at IS NULL AND a.expires_at>CURRENT_TIMESTAMP
            FOR UPDATE
        """, (token_hash,))
        activation = cursor.fetchone()
        if not activation:
            return jsonify({"success": False, "message": "Activation link is invalid or expired"}), 400
        password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
        cursor.execute("UPDATE users SET password_hash=%s, account_status='Active' WHERE id=%s", (password_hash, activation['user_id']))
        cursor.execute("UPDATE tenant_memberships SET status='ACTIVE' WHERE user_id=%s AND status='ACTIVATION_REQUIRED'", (activation['user_id'],))
        cursor.execute("UPDATE employee_credentials ec JOIN users u ON u.employee_id=ec.employee_id SET ec.password=%s, ec.account_status='Active' WHERE u.id=%s", (password_hash, activation['user_id']))
        cursor.execute("UPDATE account_activation_tokens SET used_at=CURRENT_TIMESTAMP WHERE id=%s", (activation['id'],))
        conn.commit()
        return jsonify({"success": True, "message": "Account activated. You can now sign in."})
    except Exception:
        conn.rollback(); raise
    finally:
        cursor.close(); conn.close()


@auth_bp.route('/credentials/<int:user_id>/resend-activation', methods=['POST'])
@require_permission("employee.update")
def resend_activation(user_id):
    """Rotate and email an activation link for a user in the admin's tenant."""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT u.id, u.email, u.account_status, tm.status AS membership_status
            FROM users u
            JOIN tenant_memberships tm ON tm.user_id = u.id
            WHERE u.id = %s AND tm.tenant_id = %s
            LIMIT 1
            FOR UPDATE
        """, (user_id, g.tenant_id))
        user = cursor.fetchone()
        if not user:
            return jsonify({"success": False, "message": "Employee account not found"}), 404
        if user['account_status'] == 'Active' and user['membership_status'] == 'ACTIVE':
            return jsonify({"success": False, "message": "This account is already active"}), 409
        if not user.get('email'):
            return jsonify({"success": False, "message": "This account has no email address"}), 400

        activation_token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(activation_token.encode()).hexdigest()
        cursor.execute("""
            UPDATE account_activation_tokens
            SET used_at = CURRENT_TIMESTAMP
            WHERE user_id = %s AND used_at IS NULL
        """, (user_id,))
        cursor.execute("""
            INSERT INTO account_activation_tokens (user_id, token_hash, expires_at)
            VALUES (%s, %s, DATE_ADD(CURRENT_TIMESTAMP, INTERVAL 24 HOUR))
        """, (user_id, token_hash))

        from services.mail_service import MailService
        activation_base = os.environ.get(
            "ACCOUNT_ACTIVATION_URL", "http://localhost:8080/activate-account"
        )
        activation_url = f"{activation_base}?token={activation_token}"
        sent = MailService.send_activation_email(user['email'], activation_url)
        if not sent:
            conn.rollback()
            return jsonify({
                "success": False,
                "message": "Activation email was not sent. Check the server SMTP configuration and try again.",
            }), 503

        conn.commit()
        write_audit("employee.activation.resent", "user", user_id)
        return jsonify({
            "success": True,
            "message": f"A new activation link was sent to {user['email']}.",
        }), 200
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


# ─── Signup ───────────────────────────────────────────────────────────────────
@auth_bp.route('/signup', methods=['POST'])
def signup():
    data     = request.get_json() or {}
    username = data.get('username', '').strip()
    email    = data.get('email', '').strip()
    password = data.get('password', '')

    if not username or not email or not password:
        return jsonify({"error": "Username, email, and password are required"}), 400

    if len(password) < 8:
        return jsonify({"error": "Password must be at least 8 characters"}), 400

    conn = get_db_connection()
    if not conn:
        return jsonify({"error": "Database error"}), 500

    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id FROM tenants WHERE slug='digidara' AND status='ACTIVE'")
        tenant = cursor.fetchone()
        if not tenant:
            return jsonify({"error": "Tenant provisioning is unavailable"}), 503
        cursor.execute("SELECT id FROM users WHERE email = %s OR username = %s", (email, username))
        if cursor.fetchone():
            return jsonify({"error": "Username or email already exists"}), 400

        cursor.execute(
            "INSERT INTO employees (tenant_id, first_name, last_name, email, designation, department) VALUES (%s,%s,%s,%s,%s,%s)",
            (tenant['id'], username, 'User', email, 'New Joiner', 'General')
        )
        employee_id   = cursor.lastrowid
        password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

        cursor.execute(
            "INSERT INTO users (employee_id, username, email, password_hash, role, account_status) VALUES (%s,%s,%s,%s,%s,%s)",
            (employee_id, username, email, password_hash, 'Employee', 'Active')
        )
        user_id = cursor.lastrowid
        cursor.execute("INSERT INTO tenant_memberships (tenant_id,user_id,employee_id,role,status) VALUES (%s,%s,%s,'EMPLOYEE','ACTIVE')", (tenant['id'], user_id, employee_id))
        conn.commit()
        return jsonify({"message": "Account created successfully", "employee_id": employee_id}), 201

    except Exception as e:
        conn.rollback()
        print(f"Error during signup: {e}")
        return jsonify({"error": "Internal server error"}), 500
    finally:
        cursor.close()
        conn.close()


# ─── Assign Credentials (Admin creates login for existing employee) ────────────
@auth_bp.route('/assign-credentials', methods=['POST'])
@require_admin
def assign_credentials():
    data        = request.get_json() or {}
    name        = data.get('name', '')
    email       = data.get('email', '').strip()
    username    = data.get('username', '').strip()
    password    = data.get('password', '')
    department  = data.get('department', 'General')
    designation = data.get('designation', 'Employee')
    role        = data.get('role', 'Employee')
    status      = data.get('status', 'Active')

    if not all([name, email, username, password]):
        return jsonify({"error": "Missing required fields"}), 400

    if len(password) < 8:
        return jsonify({"error": "Password must be at least 8 characters"}), 400

    conn = get_db_connection()
    if not conn:
        return jsonify({"error": "Database error"}), 500

    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id FROM users WHERE email=%s OR username=%s", (email, username))
        if cursor.fetchone():
            return jsonify({"error": "Username or email already exists"}), 400

        parts      = name.split(' ', 1)
        first_name = parts[0]
        last_name  = parts[1] if len(parts) > 1 else ''

        cursor.execute(
            "INSERT INTO employees (tenant_id, first_name, last_name, email, designation, department) VALUES (%s,%s,%s,%s,%s,%s)",
            (g.tenant_id, first_name, last_name, email, designation, department)
        )
        employee_id   = cursor.lastrowid
        password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

        cursor.execute(
            "INSERT INTO users (employee_id, username, email, password_hash, role, account_status) VALUES (%s,%s,%s,%s,%s,%s)",
            (employee_id, username, email, password_hash, role, status)
        )
        user_id = cursor.lastrowid
        membership_role = 'COMPANY_ADMIN' if str(role).lower() in ('admin', 'administrator') else 'EMPLOYEE'
        membership_status = 'ACTIVE' if status == 'Active' else 'SUSPENDED'
        cursor.execute("INSERT INTO tenant_memberships (tenant_id,user_id,employee_id,role,status) VALUES (%s,%s,%s,%s,%s)", (g.tenant_id, user_id, employee_id, membership_role, membership_status))
        conn.commit()

        return jsonify({
            "message":     "Credentials assigned successfully",
            "employee_id": employee_id,
            "username":    username,
            "email":       email,
            "role":        role,
            "status":      status,
            "name":        name,
            "department":  department,
            "designation": designation,
            # ✅ SECURITY FIX: Never return plaintext password in response
        }), 201

    except Exception as e:
        conn.rollback()
        print(f"Error assigning credentials: {e}")
        return jsonify({"error": "Internal server error"}), 500
    finally:
        cursor.close()
        conn.close()

# ─── Get All Credentials ──────────────────────────────────────────────────────
@auth_bp.route('/credentials', methods=['GET'])
@require_admin
def get_credentials():
    print("--- DEBUG: Starting /api/credentials fetch ---")
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        import datetime
        today = datetime.date.today().strftime('%Y-%m-%d')
        print(f"--- DEBUG: Fetching for date {today} ---")
        # Fetch credentials with today's attendance times
        query = """
            SELECT 
                u.id as user_id, 
                u.employee_id, 
                u.username, 
                u.email, 
                u.role, 
                u.account_status as status,
                tm.status as membership_status,
                u.last_login as lastLogin,
                CONCAT(e.first_name, ' ', e.last_name) as name,
                e.department,
                e.designation,
                e.upi_id,
                a.check_in_time,
                a.check_out_time
            FROM users u
            JOIN tenant_memberships tm ON tm.user_id = u.id AND tm.tenant_id = %s
            LEFT JOIN employees e ON u.employee_id = e.id
            LEFT JOIN employee_credentials ec ON u.employee_id = ec.employee_id
            LEFT JOIN (
                SELECT employee_id,
                    MIN(check_in_time) as check_in_time,
                    MAX(check_out_time) as check_out_time
                FROM attendance
                WHERE DATE(check_in_time) = %s
                GROUP BY employee_id
            ) a ON a.employee_id = u.employee_id
            ORDER BY u.id DESC
        """
        cursor.execute(query, (g.tenant_id, today))
        users = cursor.fetchall()
        
        # Format dates for frontend
        for user in users:
            if user['lastLogin']:
                user['lastLogin'] = user['lastLogin'].strftime('%Y-%m-%d %H:%M')
            else:
                user['lastLogin'] = 'Never'
            if user['check_in_time']:
                user['check_in_time'] = user['check_in_time'].strftime('%I:%M %p')
            else:
                user['check_in_time'] = None
            if user['check_out_time']:
                user['check_out_time'] = user['check_out_time'].strftime('%I:%M %p')
            else:
                user['check_out_time'] = None
                
        return jsonify({"success": True, "data": users}), 200
    except Exception as e:
        print(f"Error fetching credentials: {e}")
        return jsonify({"success": False, "message": "Failed to fetch credentials"}), 500
    finally:
        cursor.close()
        conn.close()

# ─── Update Credentials / Change Password ───────────────────────────────────────
@auth_bp.route('/credentials/<int:user_id>', methods=['PUT', 'POST'])
@require_admin
def update_credentials(user_id):
    data = request.get_json() or {}
    role = data.get('role')
    status = data.get('status')
    username = data.get('username')
    email = data.get('email')
    new_password = data.get('password') or data.get('new_password')
    
    conn = get_db_connection()
    if not conn:
        return jsonify({"error": "Database error"}), 500
    
    try:
        cursor = conn.cursor(dictionary=True)

        # Tenant-scoped: reject before touching any row if the target user
        # is not a member of the caller's own tenant, so a Company Admin in
        # one tenant cannot mutate a user in another tenant by guessing an id.
        cursor.execute(
            "SELECT 1 FROM tenant_memberships WHERE user_id = %s AND tenant_id = %s",
            (user_id, g.tenant_id),
        )
        if not cursor.fetchone():
            return jsonify({"success": False, "message": "User not found"}), 404

        # Build dynamic query for 'users' table
        update_parts = []
        params = []
        
        if role:
            update_parts.append("role = %s")
            params.append(role)
        if status:
            update_parts.append("account_status = %s")
            params.append(status)
        if username:
            update_parts.append("username = %s")
            params.append(username)
        if email:
            update_parts.append("email = %s")
            params.append(email)
            
        if new_password:
            if len(new_password) < 6:
                return jsonify({"success": False, "message": "Password too short"}), 400
            hashed = bcrypt.hashpw(new_password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
            update_parts.append("password_hash = %s")
            params.append(hashed)
            
        if not update_parts:
            return jsonify({"message": "No changes requested"}), 200
            
        query = f"UPDATE users SET {', '.join(update_parts)} WHERE id = %s"
        params.append(user_id)
        cursor.execute(query, tuple(params))
        
        # Also update 'employee_credentials' table if password, role, or status changed
        # First find the employee_id for this user
        cursor.execute("SELECT employee_id FROM users WHERE id = %s", (user_id,))
        user_rec = cursor.fetchone()
        
        if user_rec and user_rec['employee_id']:
            emp_id = user_rec['employee_id']
            ec_updates = []
            ec_params = []
            
            if role:
                ec_updates.append("role = %s")
                ec_params.append(role)
            if status:
                ec_updates.append("account_status = %s")
                ec_params.append(status)
            if username:
                ec_updates.append("username = %s")
                ec_params.append(username)
            if new_password:
                hashed = bcrypt.hashpw(new_password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
                ec_updates.append("password = %s")
                ec_params.append(hashed)
            if ec_updates:
                ec_query = f"UPDATE employee_credentials SET {', '.join(ec_updates)} WHERE employee_id = %s"
                ec_params.append(emp_id)
                cursor.execute(ec_query, tuple(ec_params))
        
        conn.commit()
        return jsonify({"success": True, "message": "Credentials updated successfully"}), 200
    except Exception as e:
        print(f"Error updating credentials: {e}")
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        conn.close()

@auth_bp.route('/change-password', methods=['POST'])
def change_password():
    """Endpoint for users to change their own password from Settings"""
    data = request.get_json() or {}
    user_id = getattr(g, 'user_id', None)
    current_pw = data.get('current_password')
    new_pw = data.get('new_password')
    
    if not all([user_id, current_pw, new_pw]):
        return jsonify({"success": False, "message": "Missing required fields"}), 400
        
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
        user = cursor.fetchone()
        if not user or not bcrypt.checkpw(current_pw.encode('utf-8'), user['password_hash'].encode('utf-8')):
            return jsonify({"success": False, "message": "Incorrect current password"}), 401
            
        hashed = bcrypt.hashpw(new_pw.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        
        # Update password_hash in users table
        cursor.execute("UPDATE users SET password_hash = %s WHERE id = %s", (hashed, user_id))
        
        if user['employee_id']:
            # Also sync with employee_credentials table
            cursor.execute("UPDATE employee_credentials SET password = %s WHERE employee_id = %s", 
                         (hashed, user['employee_id']))
                         
        conn.commit()
        return jsonify({"success": True, "message": "Password changed successfully"}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        conn.close()

# ─── Revoke / Delete Credentials ──────────────────────────────────────────────
@auth_bp.route('/credentials/<int:user_id>', methods=['DELETE'])
@require_admin
def delete_credentials(user_id):
    conn = get_db_connection()
    if not conn:
        return jsonify({"error": "Database error"}), 500
    
    try:
        cursor = conn.cursor()
        # Tenant-scoped: same reasoning as update_credentials above.
        cursor.execute(
            "SELECT 1 FROM tenant_memberships WHERE user_id = %s AND tenant_id = %s",
            (user_id, g.tenant_id),
        )
        if not cursor.fetchone():
            return jsonify({"success": False, "message": "User not found"}), 404

        # Soft delete: suspend the account OR hard delete ?
        # Requirement usually prefers suspending access
        cursor.execute("UPDATE users SET account_status = 'Suspended' WHERE id = %s", (user_id,))
        conn.commit()
        return jsonify({"success": True, "message": "Access revoked successfully"}), 200
    except Exception as e:
        print(f"Error revoking access: {e}")
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        conn.close()


# ─── Self-Service Password Reset ─────────────────────────────────────────────

@auth_bp.route('/forgot-password', methods=['POST'])
@_limiter.limit("5 per hour")
def forgot_password():
    """Generates a password reset token and 'sends' it via console log"""
    data  = request.get_json() or {}
    email = data.get('email', '').strip()
    
    if not email:
        return jsonify({"success": False, "message": "Email is required"}), 400
        
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()
        
        # Security: Always return success to prevent email discovery (user enumeration)
        if not user:
            print(f"--- [SECURITY] Forgot password requested for UNREGISTERED email: {email} ---")
            return jsonify({
                "success": True, 
                "message": "If this email is registered, a reset link will be sent shortly."
            }), 200
            
        # Generate a unique 6-digit numeric OTP
        import random
        otp    = str(random.randint(100000, 999999))
        expiry = datetime.datetime.utcnow() + datetime.timedelta(minutes=15)
        
        # Store for verification (Using DB local time to prevent timezone mismatches)
        cursor.execute("""
            INSERT INTO password_resets (user_id, token, expires_at)
            VALUES (%s, %s, DATE_ADD(CURRENT_TIMESTAMP, INTERVAL 15 MINUTE))
        """, (user['id'], otp))
        
        # Send Real Email (Falling back to terminal if credentials missing)
        from services.mail_service import MailService
        email_sent = MailService.send_otp_email(email, otp)
        
        if not email_sent:
            conn.rollback()
            return jsonify({
                "success": False,
                "message": "The reset email could not be sent. Please contact an administrator."
            }), 503

        conn.commit()
        
        return jsonify({
            "success": True, 
            "message": "A secure 6-digit code has been sent to your email."
        }), 200
        
    except Exception as e:
        print(f"Error in forgot_password: {e}")
        return jsonify({"success": False, "message": "An error occurred while processing your request."}), 500
    finally:
        cursor.close()
        conn.close()

@auth_bp.route('/verify-reset-token', methods=['POST'])
def verify_reset_token():
    """Verifies if a reset token is still valid before showing the password form"""
    data  = request.get_json() or {}
    token = data.get('token')
    
    if not token:
        return jsonify({"success": False, "message": "Token is required"}), 400
        
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT id FROM password_resets 
            WHERE token = %s AND expires_at > CURRENT_TIMESTAMP AND used = FALSE
        """, (token,))
        if cursor.fetchone():
            return jsonify({"success": True}), 200
            
        return jsonify({"success": False, "message": "Link is invalid or has expired."}), 401
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        conn.close()

@auth_bp.route('/reset-password-now', methods=['POST'])
@_limiter.limit("10 per hour")
def reset_password_now():
    """Performs the final password update using a valid token"""
    data  = request.get_json() or {}
    token = data.get('token')
    new_password = data.get('password')
    
    if not token or not new_password:
        return jsonify({"success": False, "message": "Token and password are required"}), 400
        
    if len(new_password) < 8:
        return jsonify({"success": False, "message": "Password must be at least 8 characters"}), 400
        
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        # Validate token again during the final step
        cursor.execute("""
            SELECT pr.*, u.id as user_id, u.employee_id 
            FROM password_resets pr
            JOIN users u ON pr.user_id = u.id
            WHERE pr.token = %s AND pr.expires_at > CURRENT_TIMESTAMP AND pr.used = FALSE
        """, (token,))
        record = cursor.fetchone()
        
        if not record:
            return jsonify({"success": False, "message": "Invalid or expired reset token."}), 401
            
        # Hash new password
        hashed = bcrypt.hashpw(new_password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        
        # Update main user record
        cursor.execute("UPDATE users SET password_hash = %s WHERE id = %s", (hashed, record['user_id']))
        
        # Sync with legacy credentials table if applicable
        if record['employee_id']:
             cursor.execute("UPDATE employee_credentials SET password = %s WHERE employee_id = %s", 
                            (hashed, record['employee_id']))
                            
        # Burn the token so it can't be reused
        cursor.execute("UPDATE password_resets SET used = TRUE WHERE id = %s", (record['id'],))
        
        conn.commit()
        return jsonify({"success": True, "message": "Your password has been reset successfully. You can now log in."}), 200
        
    except Exception as e:
        print(f"Error in reset_password_now: {e}")
        return jsonify({"success": False, "message": "An error occurred during reset."}), 500
    finally:
        cursor.close()
        conn.close()
