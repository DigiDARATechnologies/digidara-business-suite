import bcrypt
from flask import Blueprint, request, jsonify, g
from db import get_db_connection
from middleware.auth import require_admin
from authorization import require_permission
from services.audit_service import write_audit

settings_bp = Blueprint('settings', __name__)
company_bp = Blueprint('company', __name__)


def ensure_settings_schema(conn):
    """Create missing Settings tables without requiring DDL on every request."""
    cursor = conn.cursor()
    has_support_email = False
    try:
        cursor.execute("SHOW TABLES LIKE 'user_settings'")
        if not cursor.fetchone():
            cursor.execute("""
                CREATE TABLE user_settings (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT UNIQUE NOT NULL,
                    notify_leave_status BOOLEAN DEFAULT TRUE,
                    notify_payroll BOOLEAN DEFAULT TRUE,
                    notify_announcements BOOLEAN DEFAULT TRUE,
                    email_notifications BOOLEAN DEFAULT TRUE,
                    push_notifications BOOLEAN DEFAULT TRUE,
                    theme VARCHAR(20) DEFAULT 'midnight',
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                )
            """)

        cursor.execute("SHOW TABLES LIKE 'company_profile'")
        if not cursor.fetchone():
            cursor.execute("""
                CREATE TABLE company_profile (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    company_name VARCHAR(255) NOT NULL,
                    address TEXT,
                    contact VARCHAR(50),
                    tax_id VARCHAR(100),
                    support_email VARCHAR(255),
                    shift_start TIME DEFAULT '09:00:00',
                    shift_end TIME DEFAULT '18:00:00',
                    auto_checkout BOOLEAN DEFAULT TRUE,
                    gps_fence BOOLEAN DEFAULT TRUE,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
                )
            """)

        cursor.execute("SHOW COLUMNS FROM company_profile LIKE 'support_email'")
        has_support_email = bool(cursor.fetchone())
        conn.commit()
        return has_support_email
    finally:
        cursor.close()


# SETTINGS
@settings_bp.route('/password', methods=['PUT'])
@require_admin
def update_admin_password():
    data = request.json
    new_password = data.get('password')
    username = data.get('username')

    if not new_password or not username:
        return jsonify({'success': False, 'message': 'Missing data'}), 400

    conn = get_db_connection()
    cursor = conn.cursor()
    password_hash = bcrypt.hashpw(new_password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    # Tenant-scoped: only an admin username within the caller's own tenant
    # membership can be targeted, so a Company Admin in one tenant can never
    # overwrite an admin's password in another tenant by guessing a username.
    cursor.execute(
        """
        UPDATE users u
        JOIN tenant_memberships tm ON tm.user_id = u.id
        SET u.password_hash = %s
        WHERE u.username = %s AND u.role = 'Admin' AND tm.tenant_id = %s
        """,
        (password_hash, username, g.tenant_id),
    )
    updated = cursor.rowcount

    conn.commit()
    cursor.close()
    conn.close()

    if updated > 0:
        return jsonify({'success': True, 'message': 'Admin password updated'})
    return jsonify({'success': False, 'message': 'Admin user not found'}), 404

@settings_bp.route('/notifications', methods=['GET'])
def get_notification_preferences():
    user_id = getattr(g, 'user_id', None)
    if not user_id:
        return jsonify({'success': False, 'message': 'Authenticated user could not be identified.'}), 400
    
    conn = get_db_connection()
    ensure_settings_schema(conn)
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            INSERT INTO user_settings (user_id)
            VALUES (%s)
            ON DUPLICATE KEY UPDATE user_id = VALUES(user_id)
        """, (user_id,))
        conn.commit()
        cursor.execute("SELECT * FROM user_settings WHERE user_id = %s", (user_id,))
        prefs = cursor.fetchone()
        return jsonify({'success': True, 'data': prefs})
    finally:
        cursor.close()
        conn.close()

@settings_bp.route('/notifications', methods=['PUT'])
def update_notification_preferences():
    data = request.get_json(silent=True) or {}
    user_id = getattr(g, 'user_id', None)
    if not user_id:
        return jsonify({'success': False, 'message': 'Authenticated user could not be identified.'}), 400
    
    conn = get_db_connection()
    ensure_settings_schema(conn)
    cursor = conn.cursor()
    try:
        cursor.execute("""
            INSERT INTO user_settings (
                user_id, notify_leave_status, notify_payroll,
                notify_announcements, email_notifications, push_notifications
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                notify_leave_status = VALUES(notify_leave_status),
                notify_payroll = VALUES(notify_payroll),
                notify_announcements = VALUES(notify_announcements),
                email_notifications = VALUES(email_notifications),
                push_notifications = VALUES(push_notifications)
        """, (
            user_id,
            bool(data.get('notify_leave_status', True)),
            bool(data.get('notify_payroll', True)),
            bool(data.get('notify_announcements', True)),
            bool(data.get('email_notifications', True)),
            bool(data.get('push_notifications', True))
        ))
        conn.commit()
        return jsonify({'success': True, 'message': 'Preferences updated'})
    finally:
        cursor.close()
        conn.close()

# COMPANY PROFILE
@company_bp.route('/', methods=['GET'])
@require_permission("tenant.settings.read")
def get_company():
    conn = get_db_connection()
    ensure_settings_schema(conn)
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM company_profile WHERE tenant_id=%s LIMIT 1", (g.tenant_id,))
    profile = cursor.fetchone()
    cursor.close()
    conn.close()
    
    if profile:
        # Convert TIME objects to HH:mm for JSON serialization (frontend compatibility)
        for key in ['shift_start', 'shift_end']:
            if profile.get(key):
                # timedelta or string
                val = profile[key]
                if hasattr(val, 'seconds'): # timedelta
                    hours = val.seconds // 3600
                    minutes = (val.seconds // 60) % 60
                    profile[key] = f"{hours:02d}:{minutes:02d}"
                else:
                    profile[key] = str(val)[:5]

    return jsonify({'success': True, 'data': profile or {}})

@company_bp.route('/', methods=['POST'])
@require_permission("tenant.settings.update")
def save_company():
    data = request.get_json(silent=True) or {}
    conn = get_db_connection()
    has_support_email = ensure_settings_schema(conn)
    cursor = conn.cursor()
    
    # Helper to get with camelCase fallback
    def get_val(key, default=None):
        camel = ''.join(x.capitalize() for x in key.split('_'))
        camel = camel[0].lower() + camel[1:]
        return data.get(key, data.get(camel, default))

    fields = [
        'company_name', 'address', 'contact', 'tax_id',
        'shift_start', 'shift_end', 'auto_checkout', 'gps_fence'
    ]
    values = [
        get_val('company_name'), get_val('address'), get_val('contact'), get_val('tax_id'),
        get_val('shift_start', '09:00:00'), get_val('shift_end', '18:00:00'),
        get_val('auto_checkout', True), get_val('gps_fence', True)
    ]
    if has_support_email:
        fields.insert(4, 'support_email')
        values.insert(4, get_val('support_email'))

    cursor.execute("SELECT id FROM company_profile WHERE tenant_id=%s LIMIT 1", (g.tenant_id,))
    exists = cursor.fetchone()
    
    if exists:
        assignments = ", ".join(f"{field}=%s" for field in fields)
        cursor.execute(
            f"UPDATE company_profile SET {assignments} WHERE id=%s AND tenant_id=%s",
            (*values, exists[0], g.tenant_id)
        )
    else:
        columns = ", ".join(fields)
        placeholders = ", ".join(["%s"] * len(fields))
        cursor.execute(
            f"INSERT INTO company_profile (tenant_id, {columns}) VALUES (%s, {placeholders})",
            (g.tenant_id, *values)
        )
        
    conn.commit()
    cursor.close()
    conn.close()

    write_audit("tenant.settings.update", "company_profile", exists[0] if exists else None)

    return jsonify({'success': True, 'message': 'Profile saved'})
