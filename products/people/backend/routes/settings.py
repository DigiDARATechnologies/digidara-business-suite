from services.password_policy import valid_password, hash_password, PASSWORD_ERROR
import bcrypt
from flask import Blueprint, request, jsonify, g
from db import get_db_connection
from authorization import require_permission
from services.audit_service import write_audit, close_safely
import json
from urllib.parse import urlsplit

settings_bp = Blueprint('settings', __name__)
company_bp = Blueprint('company', __name__)

COMPANY_PROFILE_DETAIL_FIELDS = frozenset({
    'brandName', 'companyType', 'industry', 'incorporationDate', 'companyStatus',
    'website', 'isoCertified', 'address1', 'address2', 'city', 'state', 'pincode',
    'country', 'whatsapp', 'facebook', 'instagram', 'linkedin', 'twitter', 'youtube',
    'mission', 'vision', 'founderName', 'founderTitle', 'founderSummary', 'founderBio',
    'founderExpertise', 'professionalsTrained', 'strategicPartners', 'globalHubs',
    'trustScore', 'placementRate', 'careerHighlights'
})

# These values are rendered as hyperlinks in the company profile.  Keep the
# allowlist at the API boundary so a malicious URL cannot be stored for another
# employee to click, including when the profile is updated outside this UI.
COMPANY_PROFILE_URL_FIELDS = frozenset({
    'website', 'facebook', 'instagram', 'linkedin', 'twitter', 'youtube',
})


def is_http_url(value):
    """Return whether a non-empty profile link is an absolute HTTP(S) URL."""
    try:
        parsed = urlsplit(value)
    except (TypeError, ValueError):
        return False
    return parsed.scheme.lower() in {'http', 'https'} and bool(parsed.netloc)


# SETTINGS
@settings_bp.route('/password', methods=['PUT'])
@require_permission("tenant.settings.update")
def update_admin_password():
    data = request.json
    new_password = data.get('password')
    username = data.get('username')

    if not new_password or not username:
        return jsonify({'success': False, 'message': 'Missing data'}), 400

    if not valid_password(new_password):
        return jsonify(success=False, message=PASSWORD_ERROR), 400

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        password_hash = hash_password(new_password)
        # Tenant-scoped: only an admin username within the caller's own tenant
        # membership can be targeted, so a Company Admin in one tenant can never
        # overwrite an admin's password in another tenant by guessing a username.
        cursor.execute(
            """
            UPDATE users u
            JOIN tenant_memberships tm ON tm.user_id = u.id
            SET u.password_hash = %s
            WHERE u.username = %s AND tm.role IN ('COMPANY_ADMIN','HR_ADMIN','PLATFORM_SUPER_ADMIN') AND tm.tenant_id = %s
            """,
            (password_hash, username, g.tenant_id),
        )
        updated = cursor.rowcount
        cursor.execute("UPDATE employee_credentials ec JOIN users u ON u.employee_id=ec.employee_id JOIN tenant_memberships tm ON tm.user_id=u.id SET ec.password=u.password_hash WHERE u.username=%s AND tm.tenant_id=%s AND tm.role IN ('COMPANY_ADMIN','HR_ADMIN','PLATFORM_SUPER_ADMIN')", (username, g.tenant_id))

        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        close_safely(cursor, conn)

    if updated > 0:
        return jsonify({'success': True, 'message': 'Admin password updated'})
    return jsonify({'success': False, 'message': 'Admin user not found'}), 404

@settings_bp.route('/notifications', methods=['GET'])
def get_notification_preferences():
    user_id = getattr(g, 'user_id', None)
    if not user_id:
        return jsonify({'success': False, 'message': 'Authenticated user could not be identified.'}), 400
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            INSERT INTO user_settings (user_id)
            VALUES (%s)
            ON DUPLICATE KEY UPDATE user_id = VALUES(user_id)
        """, (user_id,))
        cursor.execute("SELECT * FROM user_settings WHERE user_id = %s", (user_id,))
        prefs = cursor.fetchone()
        conn.commit()
        return jsonify({'success': True, 'data': prefs})
    finally:
        close_safely(cursor, conn)

@settings_bp.route('/notifications', methods=['PUT'])
def update_notification_preferences():
    data = request.get_json(silent=True) or {}
    user_id = getattr(g, 'user_id', None)
    if not user_id:
        return jsonify({'success': False, 'message': 'Authenticated user could not be identified.'}), 400
    
    conn = get_db_connection()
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
        close_safely(cursor, conn)

# COMPANY PROFILE
@company_bp.route('/', methods=['GET'])
@require_permission("tenant.settings.read")
def get_company():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM company_profile WHERE tenant_id=%s LIMIT 1", (g.tenant_id,))
    profile = cursor.fetchone()
    close_safely(cursor, conn)
    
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
        raw_details = profile.get('profile_details')
        if isinstance(raw_details, str):
            try:
                raw_details = json.loads(raw_details)
            except (TypeError, ValueError):
                raw_details = {}
        details = raw_details if isinstance(raw_details, dict) else {}
        profile['profile_details'] = {
            key: value for key, value in details.items()
            if key in COMPANY_PROFILE_DETAIL_FIELDS
        }

    return jsonify({'success': True, 'data': profile or {}})

@company_bp.route('/', methods=['POST'])
@require_permission("tenant.settings.update")
def save_company():
    data = request.get_json(silent=True) or {}
    raw_details = data.get('profile_details', data.get('profileDetails', {}))
    if not isinstance(raw_details, dict):
        return jsonify({'success': False, 'message': 'Profile details must be an object.'}), 400
    details = {
        key: str(value).strip()[:10000]
        for key, value in raw_details.items()
        if key in COMPANY_PROFILE_DETAIL_FIELDS and value is not None
    }
    invalid_url_fields = [
        field for field in COMPANY_PROFILE_URL_FIELDS
        if details.get(field) and not is_http_url(details[field])
    ]
    if invalid_url_fields:
        return jsonify({
            'success': False,
            'message': 'Website and social links must use an http:// or https:// URL.',
            'fields': invalid_url_fields,
        }), 400

    # Helper to get with camelCase fallback
    def get_val(key, default=None):
        camel = ''.join(x.capitalize() for x in key.split('_'))
        camel = camel[0].lower() + camel[1:]
        return data.get(key, data.get(camel, default))

    fields = [
        'company_name', 'address', 'contact', 'tax_id',
        'shift_start', 'shift_end', 'auto_checkout', 'gps_fence', 'profile_details'
    ]
    conn = get_db_connection()
    has_support_email = True  # Guaranteed by ordered migrations.
    cursor = conn.cursor()
    values = [
        get_val('company_name'), get_val('address'), get_val('contact'), get_val('tax_id'),
        get_val('shift_start', '09:00:00'), get_val('shift_end', '18:00:00'),
        get_val('auto_checkout', True), get_val('gps_fence', True), json.dumps(details)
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
    close_safely(cursor, conn)

    write_audit("tenant.settings.update", "company_profile", exists[0] if exists else None)

    return jsonify({'success': True, 'message': 'Profile saved'})
