from services.password_policy import valid_password, hash_password, verify_password, PASSWORD_ERROR
from services.lockout_service import is_locked, record_failure, reset_failures
from flask import Blueprint, request, jsonify, g
import bcrypt
import logging
import os
import secrets
import hashlib
from db import get_db_connection
from rate_limits import limiter as _limiter, account_key, actor_key, activation_recipient_key
from session_security import (issue_session, exchange_session, revoke_user_sessions, security_event,
                              set_refresh_cookie, clear_refresh_cookie, legacy_refresh_body_allowed,
                              list_active_sessions, revoke_family, revoke_jti,
                              REFRESH_COOKIE_NAME)
from authorization import require_permission
from config import Config
from services.audit_service import write_audit, close_safely
from services.employee_numbers import next_employee_number
from crm_sso import issue_crm_sso_token

auth_bp = Blueprint('auth', __name__)
_DUMMY_PASSWORD_HASH = bcrypt.hashpw(b"digidara-dummy-timing-equalizer", bcrypt.gensalt()).decode("utf-8")

@auth_bp.after_request
def prevent_auth_response_caching(response):
    response.headers['Cache-Control'] = 'no-store'
    return response

# ─── Login ────────────────────────────────────────────────────────────────────
@auth_bp.route('/login', methods=['POST'])
@_limiter.limit("10 per minute")
@_limiter.limit("30 per hour", key_func=account_key)
def login():
    try:
        data = request.get_json()
        if not data:
            return jsonify({"error": "Invalid request format. Please send JSON data."}), 400

        email = data.get('email')
        password = data.get('password')

        # Type check before calling string methods
        if not isinstance(email, str) or not isinstance(password, str):
            return jsonify({"error": "Email and password are required"}), 400

        email = email.strip()
        password = password.strip()

        if not email or not password:
            return jsonify({"error": "Email and password are required"}), 400

        client_ip = request.remote_addr or "unknown"
        locked, retry_after = is_locked(email, client_ip)
        if locked:
            write_audit(
                "auth.login.failure",
                "session",
                result="FAILURE",
                metadata={"reason": "account_locked", "retry_after": retry_after},
            )
            return jsonify({"error": "Invalid credentials. Please try again."}), 401

        conn = get_db_connection()
        if not conn:
            return jsonify({"error": "Database error"}), 500

        try:
            cursor = conn.cursor(dictionary=True)
            tenant_slug = str(data.get('tenant_slug') or '').strip().lower()
            identifier_filter = "(LOWER(u.email) = LOWER(%s) OR LOWER(u.username) = LOWER(%s)"
            identifier_params = [email, email]
            if email.isdigit():
                identifier_filter += " OR u.employee_id = %s"
                identifier_params.append(int(email))
            identifier_filter += ")"

            if tenant_slug:
                cursor.execute(
                    "SELECT u.* FROM users u JOIN tenants t ON t.id = u.tenant_id "
                    "WHERE t.slug = %s AND " + identifier_filter + " FOR UPDATE",
                    [tenant_slug] + identifier_params)
                user = cursor.fetchone()
            else:
                cursor.execute(
                    "SELECT u.id FROM users u WHERE " + identifier_filter,
                    tuple(identifier_params))
                if len(cursor.fetchall()) > 1:
                    cursor.execute(
                        "SELECT t.name, t.slug FROM users u JOIN tenants t ON t.id = u.tenant_id "
                        "WHERE " + identifier_filter,
                        tuple(identifier_params))
                    workspaces = [{'name': r['name'], 'slug': r['slug']} for r in cursor.fetchall()]
                    return jsonify({
                        "success": False,
                        "error": "This email is used by multiple workspaces. Select your workspace to continue.",
                        "code": "TENANT_REQUIRED",
                        "workspaces": workspaces
                    }), 409
                cursor.execute(
                    "SELECT u.* FROM users u WHERE " + identifier_filter + " FOR UPDATE",
                    tuple(identifier_params))
                user = cursor.fetchone()


            candidate_hash = (user.get('password_hash') if user else None) or _DUMMY_PASSWORD_HASH
            password_ok, needs_rehash = verify_password(password, candidate_hash)
            if not user:
                # Equalize timing for unknown user when candidate_hash was dummy bcrypt
                password_ok = False

            if not user or not password_ok:
                record_failure(email, client_ip)
                write_audit(
                    "auth.login.failure",
                    "session",
                    result="FAILURE",
                    metadata={"reason": "unknown_user" if not user else "invalid_credentials"},
                )
                return jsonify({"error": "Invalid credentials. Please try again."}), 401

            if user['account_status'] != 'Active':
                record_failure(email, client_ip)
                write_audit(
                    "auth.login.failure",
                    "user",
                    user['id'],
                    result="FAILURE",
                    metadata={"reason": "account_inactive", "account_status": user['account_status']},
                )
                return jsonify({"error": "Invalid credentials. Please try again."}), 401

            reset_failures(email, client_ip)
            if needs_rehash:
                try:
                    new_argon2_hash = hash_password(password)
                    cursor.execute("UPDATE users SET password_hash = %s WHERE id = %s", (new_argon2_hash, user['id']))
                    user['password_hash'] = new_argon2_hash
                except Exception:
                    pass

            role          = str(user['role']).strip()
            redirect_path = "/dashboard" if role.lower() == "admin" else "/employee/dashboard"
            
            cursor.execute("""
                SELECT tm.id, tm.role, tm.tenant_id, tm.employee_id, t.status AS tenant_status
                FROM tenant_memberships tm JOIN tenants t ON t.id=tm.tenant_id
                WHERE tm.user_id=%s AND tm.status='ACTIVE' AND t.status='ACTIVE'
                AND (tm.employee_id IS NULL OR EXISTS (SELECT 1 FROM employees e WHERE e.id=tm.employee_id AND e.tenant_id=tm.tenant_id AND e.status='Active'))
                ORDER BY tm.id ASC LIMIT 2
            """, (user['id'],))
            memberships = cursor.fetchall()
            if len(memberships) != 1:
                return jsonify({"error": "A single active tenant membership is required. Contact an administrator."}), 403
            membership = memberships[0]
            role = membership['role']

            # Enterprise Multi-Factor Authentication: challenge when enrolled, or enforce for admin roles if enabled
            if user.get('mfa_enabled') and user.get('mfa_secret_encrypted'):
                from routes.mfa import issue_mfa_challenge_token
                mfa_token = issue_mfa_challenge_token(user['id'], membership['id'])
                write_audit("auth.login.mfa_prompted", "user", user['id'])
                return jsonify({
                    "success": True,
                    "mfa_required": True,
                    "mfa_token": mfa_token,
                    "user_id": user['id']
                }), 200

            mandatory_admin_mfa = os.environ.get("MANDATORY_ADMIN_MFA", "false").strip().lower() in ("1", "true", "yes")
            if mandatory_admin_mfa and role in ("PLATFORM_SUPER_ADMIN", "COMPANY_ADMIN", "HR_ADMIN"):
                from routes.mfa import issue_mfa_challenge_token
                setup_token = issue_mfa_challenge_token(user['id'], membership['id'], purpose="mfa_enrollment_required")
                write_audit("auth.login.mfa_enrollment_required", "user", user['id'])
                return jsonify({
                    "success": False,
                    "mfa_enrollment_required": True,
                    "mfa_setup_token": setup_token,
                    "message": "Multi-factor authentication enrollment is mandatory for your role."
                }), 403

            redirect_path = "/dashboard" if role in ('COMPANY_ADMIN', 'HR_ADMIN', 'PLATFORM_SUPER_ADMIN') else "/employee/dashboard"
            response_role = "Administrator" if role in ('COMPANY_ADMIN', 'HR_ADMIN', 'PLATFORM_SUPER_ADMIN') else "Employee"
            tokens = issue_session(
                cursor,
                user,
                membership['id'],
                user_agent=request.headers.get('User-Agent'),
                ip_address=request.remote_addr,
            )

            cursor.execute("UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE id = %s", (user['id'],))

            # Fetch employee's real name and profile picture for personalized greeting
            full_name = user['username']
            profile_picture = None
            department = None
            employee_number = None
            if user.get('employee_id'):
                cursor.execute("SELECT first_name, last_name, profile_picture, department, employee_number FROM employees WHERE id = %s", (user['employee_id'],))
                emp = cursor.fetchone()
                if emp:
                    profile_picture = emp.get('profile_picture')
                    department = emp.get('department')
                    employee_number = emp.get('employee_number')
                    if emp.get('first_name'):
                        full_name = f"{emp['first_name']} {emp.get('last_name', '')}".strip()

            conn.commit()
            # Shared login: a short-lived token CRM's /api/auth/sso accepts to
            # recognize this same person there, without asking them to log in
            # again. None when PEOPLE_CRM_SSO_SECRET isn't configured -- the
            # frontend simply doesn't show an "Open CRM" link in that case.
            crm_sso_token = issue_crm_sso_token(user['email'], full_name, role)
            payload = {
                "token":          tokens["token"],
                "role":           response_role,
                "role_key":       role,
                "redirect":       redirect_path,
                "crm_sso_token":  crm_sso_token,
                "user": {
                    "id":          user['id'],
                    "employee_id": user['employee_id'],
                    "employee_number": employee_number,
                    "username":    user['username'],
                    "email":       user['email'],
                    "role":        response_role,
                    "role_key":    role,
                    "name":        full_name,
                    "profile_picture": profile_picture,
                    "department":  department
                }
            }
            if legacy_refresh_body_allowed():
                payload['refresh_token'] = tokens['refresh_token']
            return set_refresh_cookie(jsonify(payload), tokens['refresh_token']), 200

        except Exception:
            logging.getLogger(__name__).warning('login_unexpected_error')
            return jsonify({"error": "Internal server error"}), 500
        finally:
            close_safely(locals().get('cursor'), conn)

    except Exception:
        logging.getLogger(__name__).warning('login_unexpected_error')
        return jsonify({"error": "Internal server error"}), 500


def _verify_cookie_csrf():
    """Enforce Origin/Referer allowlist (and optional double-submit CSRF) on cookie-authenticated endpoints."""
    strict = (
        Config.ENVIRONMENT in ('production', 'prod')
        or os.environ.get('CSRF_STRICT_ENABLED', 'false').strip().lower() in ('1', 'true', 'yes')
    )
    if not strict:
        return True
    raw_origins = os.environ.get("CORS_ORIGINS", Config.CORS_ORIGINS or "")
    allowed = {o.strip().rstrip('/') for o in raw_origins.split(",") if o.strip()}
    origin = (request.headers.get("Origin") or "").strip().rstrip('/')
    referer = (request.headers.get("Referer") or "").strip()
    if origin:
        return origin in allowed
    if referer:
        from urllib.parse import urlparse
        parsed = urlparse(referer)
        ref_origin = f"{parsed.scheme}://{parsed.netloc}".rstrip('/')
        return ref_origin in allowed
    return False


@auth_bp.route('/refresh-token', methods=['POST'])
@_limiter.limit("30 per minute")
def refresh_token():
    if request.cookies.get(REFRESH_COOKIE_NAME) and not _verify_cookie_csrf():
        security_event('csrf_rejected')
        return jsonify(success=False, error="Invalid request origin", code="CSRF_FAILED"), 403
    data = request.get_json(silent=True)
    try:
        raw = request.cookies.get(REFRESH_COOKIE_NAME)
        if raw is None and legacy_refresh_body_allowed() and isinstance(data, dict):
            raw = data.get('refresh_token')
        result = exchange_session(
            raw,
            user_agent=request.headers.get('User-Agent'),
            ip_address=request.remote_addr,
        )
        if result is not None:
            refresh = result.pop('refresh_token')
            payload = dict(result)
            if legacy_refresh_body_allowed():
                payload['refresh_token'] = refresh
            response = jsonify(success=True, **payload)
            response.headers['Cache-Control'] = 'no-store'
            return set_refresh_cookie(response, refresh)
    except Exception:
        pass
    security_event('refresh_rejection')
    response = jsonify(success=False, error="Session expired or invalid. Please sign in again.", code="SESSION_INVALID")
    clear_refresh_cookie(response)
    return response, 401


@auth_bp.route('/logout', methods=['POST'])
@_limiter.limit("120 per minute")
def logout():
    if request.cookies.get(REFRESH_COOKIE_NAME) and not _verify_cookie_csrf():
        security_event('csrf_rejected')
        return jsonify(success=False, error="Invalid request origin", code="CSRF_FAILED"), 403
    data = request.get_json(silent=True)
    try:
        current_payload = getattr(g, 'current_user', None) or {}
        if current_payload.get('jti'):
            revoke_jti(current_payload['jti'])
        raw = request.cookies.get(REFRESH_COOKIE_NAME)
        if raw is None and legacy_refresh_body_allowed() and isinstance(data, dict):
            raw = data.get('refresh_token')
        exchange_session(raw, logout=True)
    except Exception:
        return jsonify(success=False, error="Unable to end session."), 503
    # Idempotent and indistinguishable for missing, unknown, and revoked credentials.
    response = jsonify(success=True, message="Logged out successfully")
    clear_refresh_cookie(response)
    return response


@auth_bp.route('/sessions', methods=['GET'])
@_limiter.limit("60 per minute")
def get_active_sessions():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        sessions = list_active_sessions(cursor, g.user_id)
        current_sid = (getattr(g, 'current_user', None) or {}).get('session_id')
        for item in sessions:
            item['current'] = (item['session_id'] == current_sid)
        return jsonify(success=True, data=sessions), 200
    finally:
        close_safely(cursor, conn)


@auth_bp.route('/sessions/<string:family_id>', methods=['DELETE'])
@_limiter.limit("30 per minute")
def revoke_single_session(family_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        revoke_family(cursor, family_id, g.user_id)
        conn.commit()
        write_audit("auth.session.revoked", "session", family_id)
        return jsonify(success=True, message="Session revoked"), 200
    except Exception:
        conn.rollback()
        return jsonify(success=False, error="Unable to revoke session."), 503
    finally:
        close_safely(cursor, conn)


@auth_bp.route('/logout-all', methods=['POST'])
@_limiter.limit("30 per minute")
def logout_all():
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute('SELECT id FROM users WHERE id=%s FOR UPDATE', (g.user_id,))
        cursor.fetchone()
        revoke_user_sessions(cursor, g.user_id)
        conn.commit()
        return jsonify(success=True, message="All sessions ended")
    except Exception:
        conn.rollback()
        return jsonify(success=False, error="Unable to end sessions."), 503
    finally:
        close_safely(cursor, conn)


@auth_bp.route('/session', methods=['GET'])
def current_session():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        # The username is a login identifier (for example "raj41"), not the
        # employee-facing name. Join the tenant-owned employee record so every
        # shared header/menu receives the same display identity as My Profile.
        cursor.execute('''
            SELECT u.id, u.username, u.email, u.employee_id,
                   e.first_name, e.last_name, e.profile_picture,
                   e.department, e.employee_number,
                   u.password_set_at IS NOT NULL AS has_people_password,
                   EXISTS(
                       SELECT 1 FROM user_identities identity_provider
                       WHERE identity_provider.tenant_id=u.tenant_id
                         AND identity_provider.user_id=u.id
                         AND identity_provider.provider='google'
                   ) AS has_google_identity
            FROM users u
            LEFT JOIN employees e ON e.id=u.employee_id AND e.tenant_id=u.tenant_id
            WHERE u.id=%s
        ''', (g.user_id,))
        user = cursor.fetchone()
        if user is None:
            return jsonify(success=False, error='Session user not found'), 401
        full_name = ' '.join(part for part in (user.pop('first_name', None), user.pop('last_name', None)) if part and part.strip()).strip()
        user['name'] = full_name or user['username']
        user['has_people_password'] = bool(user['has_people_password'])
        user['has_google_identity'] = bool(user['has_google_identity'])
        user['employee_id'] = g.employee_id
        user['role'] = 'Administrator' if g.user_role in ('COMPANY_ADMIN', 'HR_ADMIN', 'PLATFORM_SUPER_ADMIN') else 'Employee'
        user['role_key'] = g.user_role
        response = jsonify(success=True, user=user)
        response.headers['Cache-Control'] = 'no-store'
        return response
    finally:
        close_safely(cursor, conn)


@auth_bp.route('/activate-account', methods=['POST'])
@_limiter.limit("10 per hour")
def activate_account():
    data = request.get_json(silent=True) or {}
    token = str(data.get('token', ''))
    password = data.get('password', '')
    if not token or not valid_password(password):
        return jsonify({"success": False, "message": PASSWORD_ERROR}), 400
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    conn = get_db_connection(); cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT a.id, a.user_id FROM account_activation_tokens a
            JOIN users u ON u.id=a.user_id
            JOIN tenant_memberships tm ON tm.user_id=u.id
            JOIN employees e ON e.id=tm.employee_id AND e.tenant_id=tm.tenant_id
            WHERE a.token_hash=%s AND a.used_at IS NULL AND a.expires_at>CURRENT_TIMESTAMP
              AND tm.status='ACTIVATION_REQUIRED' AND e.status='Active'
            FOR UPDATE
        """, (token_hash,))
        activation = cursor.fetchone()
        if not activation:
            return jsonify({"success": False, "message": "Activation link is invalid or expired"}), 400
        password_hash = hash_password(password)
        cursor.execute("UPDATE users SET password_hash=%s, password_set_at=CURRENT_TIMESTAMP, account_status='Active' WHERE id=%s", (password_hash, activation['user_id']))
        cursor.execute("UPDATE tenant_memberships SET status='ACTIVE' WHERE user_id=%s AND status='ACTIVATION_REQUIRED'", (activation['user_id'],))
        cursor.execute("UPDATE employee_credentials ec JOIN users u ON u.employee_id=ec.employee_id SET ec.password=%s, ec.account_status='Active' WHERE u.id=%s", (password_hash, activation['user_id']))
        cursor.execute("UPDATE account_activation_tokens SET used_at=CURRENT_TIMESTAMP WHERE id=%s", (activation['id'],))
        conn.commit()
        return jsonify({"success": True, "message": "Account activated. You can now sign in."})
    except Exception:
        conn.rollback(); raise
    finally:
        close_safely(cursor, conn)


@auth_bp.route('/credentials/<int:user_id>/resend-activation', methods=['POST'])
@require_permission("tenant.settings.update")
@_limiter.limit("5 per hour", key_func=activation_recipient_key)
@_limiter.limit("30 per hour", key_func=actor_key)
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
        if user['membership_status'] != 'ACTIVATION_REQUIRED':
            return jsonify({"success": False, "message": "This account is not awaiting activation"}), 409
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

        token_id = cursor.lastrowid
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        from services.audit_service import close_safely
        close_safely(cursor, conn)

    from services.activation_delivery import deliver_activation
    delivery = deliver_activation(user['email'], activation_token, token_id)
    write_audit('employee.activation.resent', 'user', user_id)
    if not delivery['activation_email_sent']:
        return jsonify(success=False, message='Activation email was not sent. Retry from Credentials.', **delivery), 503
    return jsonify(success=True, message='A new activation link was sent.', **delivery), 200


# ─── Signup ───────────────────────────────────────────────────────────────────
@auth_bp.route('/signup', methods=['POST'])
def signup():
    return jsonify({"success": False, "message": "Company enrollment is managed by your administrator. Use your activation link."}), 403


# ─── Assign Credentials (Admin creates login for existing employee) ────────────
@auth_bp.route('/assign-credentials', methods=['POST'])
@require_permission("tenant.settings.update")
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

    if not valid_password(password):
        return jsonify({"error": PASSWORD_ERROR}), 400

    conn = get_db_connection()
    if not conn:
        return jsonify({"error": "Database error"}), 500

    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT id FROM users WHERE tenant_id=%s AND (email=%s OR username=%s)",
            (g.tenant_id, email, username))
        if cursor.fetchone():
            return jsonify({"error": "Username or email already exists in this workspace"}), 400
        cursor.execute(
            "SELECT id FROM employees WHERE tenant_id=%s AND email=%s",
            (g.tenant_id, email))
        if cursor.fetchone():
            return jsonify({"error": "An employee with this email already exists in this workspace"}), 400

        parts      = name.split(' ', 1)
        first_name = parts[0]
        last_name  = parts[1] if len(parts) > 1 else ''

        employee_number = next_employee_number(cursor, g.tenant_id)
        cursor.execute(
            "INSERT INTO employees (tenant_id, first_name, last_name, email, designation, department, employee_number) VALUES (%s,%s,%s,%s,%s,%s,%s)",
            (g.tenant_id, first_name, last_name, email, designation, department, employee_number)
        )
        employee_id   = cursor.lastrowid
        password_hash = hash_password(password)

        cursor.execute(
            "INSERT INTO users (tenant_id, employee_id, username, email, password_hash, password_set_at, role, account_status) VALUES (%s,%s,%s,%s,%s,CURRENT_TIMESTAMP,%s,%s)",
            (g.tenant_id, employee_id, username, email, password_hash, role, status)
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

    except Exception:
        conn.rollback()
        logging.getLogger(__name__).exception('credentials_assign_failed')
        return jsonify({"error": "Internal server error"}), 500
    finally:
        close_safely(cursor, conn)

# ─── Get All Credentials ──────────────────────────────────────────────────────
@auth_bp.route('/credentials', methods=['GET'])
@require_permission("employee.read")
def get_credentials():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        import datetime
        today = datetime.date.today().strftime('%Y-%m-%d')
        # Fetch credentials with today's attendance times
        query = """
            SELECT 
                u.id as user_id, 
                u.employee_id, 
                u.username, 
                u.email, 
                CASE WHEN tm.role='EMPLOYEE' THEN 'Employee' ELSE 'Admin' END AS role,
                u.account_status as status,
                tm.status as membership_status,
                CASE
                    WHEN tm.status='ACTIVATION_REQUIRED' THEN 'Pending Activation'
                    ELSE u.account_status
                END as display_status,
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
            LEFT JOIN (
                SELECT employee_id,
                    MIN(check_in_time) as check_in_time,
                    MAX(check_out_time) as check_out_time
                FROM attendance
                WHERE DATE(check_in_time) = %s
                GROUP BY employee_id
            ) a ON a.employee_id = u.employee_id
            WHERE (e.id IS NULL OR e.status != 'Terminated')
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
    except Exception:
        logging.getLogger(__name__).exception('credentials_fetch_failed')
        return jsonify({"success": False, "message": "Failed to fetch credentials"}), 500
    finally:
        close_safely(cursor, conn)

# ─── Update Credentials / Change Password ───────────────────────────────────────
@auth_bp.route('/credentials/<int:user_id>', methods=['PUT', 'POST'])
@require_permission("tenant.settings.update")
def update_credentials(user_id):
    data = request.get_json() or {}
    role = data.get('role')
    status = data.get('status')
    username = data.get('username')
    email = data.get('email')
    new_password = data.get('password') or data.get('new_password')
    roles = {'Admin': 'COMPANY_ADMIN', 'Administrator': 'COMPANY_ADMIN', 'COMPANY_ADMIN': 'COMPANY_ADMIN', 'HR_ADMIN': 'HR_ADMIN', 'Employee': 'EMPLOYEE', 'EMPLOYEE': 'EMPLOYEE'}
    if role and role not in roles:
        return jsonify({"success": False, "message": "Invalid role"}), 400
    membership_role = roles.get(role)
    if role:
        role = 'Employee' if membership_role == 'EMPLOYEE' else 'Admin'
    if status and status not in ('Active', 'Suspended'):
        return jsonify({"success": False, "message": "Invalid account status"}), 400

    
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
            if not valid_password(new_password):
                return jsonify({"success": False, "message": PASSWORD_ERROR}), 400
            hashed = hash_password(new_password)
            update_parts.append("password_hash = %s")
            params.append(hashed)
            update_parts.append("password_set_at = CURRENT_TIMESTAMP")
            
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
                ec_updates.append("password = %s")
                ec_params.append(hashed)
            if email:
                cursor.execute("UPDATE employees SET email=%s WHERE id=%s AND tenant_id=%s", (email, emp_id, g.tenant_id))
            if ec_updates:
                ec_query = f"UPDATE employee_credentials SET {', '.join(ec_updates)} WHERE employee_id = %s"
                ec_params.append(emp_id)
                cursor.execute(ec_query, tuple(ec_params))
        
        if membership_role:
            cursor.execute("UPDATE tenant_memberships SET role=%s WHERE user_id=%s AND tenant_id=%s", (membership_role, user_id, g.tenant_id))
        if status:
            cursor.execute("UPDATE tenant_memberships SET status=%s WHERE user_id=%s AND tenant_id=%s AND status!='ACTIVATION_REQUIRED'", ('ACTIVE' if status == 'Active' else 'SUSPENDED', user_id, g.tenant_id))
        if new_password or status == 'Suspended' or email or username:
            revoke_user_sessions(cursor, user_id, 'identity_or_account_revocation')
        conn.commit()
        return jsonify({"success": True, "message": "Credentials updated successfully"}), 200
    except Exception:
        conn.rollback()
        logging.getLogger(__name__).exception('credentials_update_failed')
        return jsonify({"success": False, "message": "Credential update could not be completed. Please try again."}), 500
    finally:
        close_safely(cursor, conn)

@auth_bp.route('/change-password', methods=['POST'])
def change_password():
    """Endpoint for users to change their own password from Settings"""
    data = request.get_json() or {}
    user_id = getattr(g, 'user_id', None)
    current_pw = data.get('current_password')
    new_pw = data.get('new_password')
    
    if new_pw and not valid_password(new_pw):
        return jsonify({'success': False, 'message': 'Password must contain 8 to 72 bytes'}), 400
    if not all([user_id, current_pw, new_pw]):
        return jsonify({"success": False, "message": "Missing required fields"}), 400
        
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
        user = cursor.fetchone()
        if not user or not bcrypt.checkpw(current_pw.encode('utf-8'), user['password_hash'].encode('utf-8')):
            return jsonify({"success": False, "message": "Incorrect current password"}), 401
            
        hashed = hash_password(new_pw)
        
        # Update password_hash in users table
        cursor.execute("UPDATE users SET password_hash = %s, password_set_at=CURRENT_TIMESTAMP WHERE id = %s", (hashed, user_id))
        
        if user['employee_id']:
            # Also sync with employee_credentials table
            cursor.execute("UPDATE employee_credentials SET password = %s WHERE employee_id = %s", 
                         (hashed, user['employee_id']))
                         
        revoke_user_sessions(cursor, user_id, 'password_event_global_revocation')
        conn.commit()
        return jsonify({"success": True, "message": "Password changed successfully"}), 200
    except Exception:
        logging.getLogger(__name__).exception('admin_password_update_failed')
        return jsonify({"success": False, "message": "Password change could not be completed. Please try again."}), 500
    finally:
        close_safely(cursor, conn)

# ─── Revoke / Delete Credentials ──────────────────────────────────────────────
@auth_bp.route('/credentials/<int:user_id>', methods=['DELETE'])
@require_permission("tenant.settings.update")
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
        cursor.execute("UPDATE tenant_memberships SET status='SUSPENDED' WHERE user_id=%s AND tenant_id=%s", (user_id, g.tenant_id))
        cursor.execute("UPDATE account_activation_tokens SET used_at=CURRENT_TIMESTAMP WHERE user_id=%s AND used_at IS NULL", (user_id,))
        revoke_user_sessions(cursor, user_id)
        conn.commit()
        return jsonify({"success": True, "message": "Access revoked successfully"}), 200
    except Exception:
        logging.getLogger(__name__).exception('access_revocation_failed')
        return jsonify({"success": False, "message": "Access revocation could not be completed. Please try again."}), 500
    finally:
        close_safely(cursor, conn)


# Account-bound reset handlers share the app's initialized limiter.
from services.password_reset import request_reset, check_reset

@auth_bp.route('/forgot-password', methods=['POST'])
@_limiter.limit("5 per hour")
@_limiter.limit("5 per hour", key_func=account_key)
def forgot_password():
    return request_reset()

@auth_bp.route('/verify-reset-token', methods=['POST'])
@_limiter.limit("10 per minute")
@_limiter.limit("20 per hour", key_func=account_key)
def verify_reset_token():
    return check_reset(consume=False)

@auth_bp.route('/reset-password-now', methods=['POST'])
@_limiter.limit("10 per minute")
@_limiter.limit("20 per hour", key_func=account_key)
def reset_password_now():
    response = check_reset(consume=True)
    if response[1] == 200:
        security_event('password_event_global_revocation')
    return response
