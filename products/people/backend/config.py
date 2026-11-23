import os
from pathlib import Path
from dotenv import load_dotenv

# Load backend settings first, then use the root file for missing values.
backend_env = Path(__file__).resolve().parent / '.env'
root_env = Path(__file__).resolve().parents[1] / '.env'
if backend_env.exists():
    load_dotenv(dotenv_path=backend_env, override=False)
if root_env.exists():
    load_dotenv(dotenv_path=root_env, override=False)

class Config:
    ENVIRONMENT = os.environ.get('APP_ENV', os.environ.get('FLASK_ENV', 'development')).lower()
    # ─── Security ─────────────────────────────────────────────────────────────
    # Standard fallback handled safely
    SECRET_KEY = os.environ.get('SECRET_KEY') or ('local-only-flask-secret' if ENVIRONMENT == 'development' else None)
    
    # JWT Secret Configuration (Used for both encoding and decoding)
    JWT_SECRET = os.environ.get('JWT_SECRET') or ('local-only-jwt-secret' if ENVIRONMENT == 'development' else None)

    # Shared login: a short-lived token minted here after a real login,
    # verified by CRM's /api/auth/sso to recognize the same person without
    # a second login. Must match CRM's PEOPLE_CRM_SSO_SECRET exactly.
    PEOPLE_CRM_SSO_SECRET = os.environ.get('PEOPLE_CRM_SSO_SECRET') or (
        'local-only-people-crm-sso-secret' if ENVIRONMENT == 'development' else None
    )

    # Google sign-in for invited users (off unless GOOGLE_OIDC_ENABLED=1 and all
    # three client values are set). Reuses CRM's Google OAuth client; People's
    # callback URL must be added to that client's authorized redirect URIs.
    GOOGLE_OIDC_ENABLED = os.environ.get('GOOGLE_OIDC_ENABLED', '0').strip() == '1'
    GOOGLE_OIDC_CLIENT_ID = os.environ.get('GOOGLE_OIDC_CLIENT_ID', '').strip()
    GOOGLE_OIDC_CLIENT_SECRET = os.environ.get('GOOGLE_OIDC_CLIENT_SECRET', '').strip()
    GOOGLE_OIDC_REDIRECT_URI = os.environ.get('GOOGLE_OIDC_REDIRECT_URI', '').strip()
    GOOGLE_OIDC_FRONTEND_URL = os.environ.get('GOOGLE_OIDC_FRONTEND_URL', '').strip()
    # Self-service signup: a new company owner creates their own workspace with Google.
    GOOGLE_TENANT_SIGNUP_ENABLED = os.environ.get('GOOGLE_TENANT_SIGNUP_ENABLED', '0').strip() == '1'
    GOOGLE_OIDC_STATE_TTL_SECONDS = max(60, min(600, int(os.environ.get('GOOGLE_OIDC_STATE_TTL_SECONDS', '300') or 300)))

    # Default Admin Credentials (Internal seeding only)
    ADMIN_EMAIL = os.environ.get('ADMIN_EMAIL')
    ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD')
    
    # ─── Database configuration ───────────────────────────────────────────────
    _db_url = os.environ.get('DATABASE_URL', '')
    if _db_url.startswith('mysql://') and not os.environ.get('DB_HOST'):
        # Parse mysql://user:password@host:port/dbname
        _temp = _db_url.replace('mysql://', '')
        _auth, _host_db = _temp.split('@')
        _user, _password = _auth.split(':')
        _host_port, _db_name = _host_db.split('/')
        if ':' in _host_port:
            _host, _port = _host_port.split(':')
        else:
            _host = _host_port
            _port = 3306
        
        DB_HOST = _host
        DB_USER = _user
        DB_PASSWORD = _password
        DB_NAME = _db_name
        DB_PORT = int(_port)
    else:
        DB_HOST = os.environ.get('DB_HOST', 'localhost')
        DB_USER = os.environ.get('DB_USER', 'root')
        DB_PASSWORD = os.environ.get('DB_PASSWORD', '')
        DB_NAME = os.environ.get('DB_NAME', 'hrms')
        DB_PORT = int(os.environ.get('DB_PORT', 3306))

    # ─── PostgreSQL (HikCentral) configuration ────────────────────────────────
    PG_HOST = os.environ.get('PG_HOST', 'localhost')
    PG_USER = os.environ.get('PG_USER', 'admin')
    PG_PASSWORD = os.environ.get('PG_PASS', '')
    PG_NAME = os.environ.get('PG_DB', 'hikcentral')
    PG_PORT = int(os.environ.get('PG_PORT', 5432))
    # HikCentral is an external database integration. Certificate validation is
    # mandatory in production so attendance data never falls back to plaintext
    # or an unauthenticated TLS connection.
    PG_SSLMODE = os.environ.get('PG_SSLMODE', 'verify-full' if ENVIRONMENT in ('production', 'prod') else 'prefer').strip().lower()
    PG_SSLROOTCERT = os.environ.get('PG_SSLROOTCERT', '').strip()

    # WhatsApp Cloud API configuration
    WHATSAPP_TOKEN = os.environ.get('WHATSAPP_TOKEN')
    PHONE_NUMBER_ID = os.environ.get('PHONE_NUMBER_ID')
    VERIFY_TOKEN = os.environ.get('VERIFY_TOKEN')
    WHATSAPP_API_VERSION = os.environ.get('WHATSAPP_API_VERSION', 'v20.0')
    WHATSAPP_LEAVE_TEMPLATE = os.environ.get('WHATSAPP_LEAVE_TEMPLATE', 'leave_application_alert')
    WHATSAPP_ATTENDANCE_TEMPLATE = os.environ.get('WHATSAPP_ATTENDANCE_TEMPLATE', 'digidara_people_attendence')
    WHATSAPP_TEMPLATE_LANGUAGE = os.environ.get('WHATSAPP_TEMPLATE_LANGUAGE', 'en_US')
    WHATSAPP_LEAVE_NOTIFY_TO = os.environ.get('WHATSAPP_LEAVE_NOTIFY_TO')
    WHATSAPP_ATTENDANCE_NOTIFY_TO = os.environ.get('WHATSAPP_ATTENDANCE_NOTIFY_TO')
    COMPANY_NAME = os.environ.get('COMPANY_NAME', 'DigiDARA Technologies Private Limited')
    AI_SQL_ENABLED = os.environ.get('AI_SQL_ENABLED', 'false').lower() in ('1', 'true', 'yes')
    # N13: The one tenant slug that owns the legacy HikCentral integration.
    LEGACY_INTEGRATION_OWNER_SLUG = os.environ.get('LEGACY_INTEGRATION_OWNER_SLUG', 'digidara')
    CORS_ORIGINS = os.environ.get('CORS_ORIGINS', '')
    TRUSTED_PROXY_CIDRS = os.environ.get('TRUSTED_PROXY_CIDRS', '')
    TRUSTED_PROXY_HOPS = int(os.environ.get('TRUSTED_PROXY_HOPS', '1'))
    RATELIMIT_STORAGE_URI = os.environ.get('RATELIMIT_STORAGE_URI', 'memory://')
    APP_TIMEZONE = os.environ.get('APP_TIMEZONE', 'Asia/Kolkata')
    FIELD_ENCRYPTION_KEY = os.environ.get('FIELD_ENCRYPTION_KEY')
    AI_PRIVACY_POLICY = os.environ.get('AI_PRIVACY_POLICY', 'STRICT').strip().upper()
    MFA_TOTP_ISSUER = os.environ.get('MFA_TOTP_ISSUER', 'BizDARA People')

    @classmethod
    def validate(cls):
        if cls.ENVIRONMENT in ('production', 'prod'):
            missing = [name for name in ('SECRET_KEY', 'JWT_SECRET', 'DB_HOST', 'DB_USER', 'DB_PASSWORD', 'DB_NAME') if not getattr(cls, name)]
            if missing:
                raise RuntimeError(f"Missing required production configuration: {', '.join(missing)}")
            if len(cls.JWT_SECRET) < 32 or len(cls.SECRET_KEY) < 32:
                raise RuntimeError("Production SECRET_KEY and JWT_SECRET must each be at least 32 characters")
            placeholders=('replace-with','changeme','change-me','local-only')
            if any(str(value).lower().startswith(marker) for value in (cls.SECRET_KEY,cls.JWT_SECRET,cls.DB_PASSWORD) for marker in placeholders):
                raise RuntimeError("Production configuration contains a placeholder credential")
            if getattr(cls, 'FIELD_ENCRYPTION_KEY', None) is not None:
                if any(str(cls.FIELD_ENCRYPTION_KEY).lower().startswith(marker) for marker in placeholders):
                    raise RuntimeError("Production configuration contains a placeholder credential")
            if cls.RATELIMIT_STORAGE_URI.startswith('memory://'):
                raise RuntimeError("Production requires a shared RATELIMIT_STORAGE_URI")
            if cls.TRUSTED_PROXY_HOPS != 1 or not cls.TRUSTED_PROXY_CIDRS:
                raise RuntimeError("Production requires one explicitly trusted proxy hop and TRUSTED_PROXY_CIDRS")
            if '*' in [origin.strip() for origin in cls.CORS_ORIGINS.split(',')]:
                raise RuntimeError("Production CORS_ORIGINS cannot contain wildcard origins")
            from zoneinfo import ZoneInfo
            ZoneInfo(cls.APP_TIMEZONE)

# ============================================================
# OFFICE LOCATION CONFIGURATION (Tiruchirappalli)
# no.8 peruiyasamy towers, scnd floor, Sathiram bus stand near
# ============================================================
OFFICE_LOCATION = {
    'latitude': 10.8315,       # Trichy Office Latitude
    'longitude': 78.6937,      # Trichy Office Longitude
    'address': 'Main Office - Tiruchirappalli'
}

# Geofencing radius in meters
ALLOWED_RADIUS_METERS = 100  # Updated to 100m as per user request

# ⚠️ ENABLING GPS CHECK - bypassed so remote testers can use the app naturally
BYPASS_GEOFENCING = False

# GPS Accuracy Settings
GPS_CONFIG = {
    'enable_high_accuracy': True,  # Use GPS instead of WiFi/cell
    'timeout_ms': 15000,          # Maximum time to get location (ms)
    'maximum_age_ms': 0,          # Don't use cached location
    'min_accuracy_meters': 50     # Reject if accuracy worse than this
}

# ============================================================
# HELPER FUNCTIONS
# ============================================================

def get_office_coordinates():
    """Get office latitude and longitude"""
    return OFFICE_LOCATION['latitude'], OFFICE_LOCATION['longitude']

def get_allowed_radius():
    """Get allowed check-in radius in meters"""
    return ALLOWED_RADIUS_METERS

def get_gps_config():
    """Get GPS configuration settings"""
    return GPS_CONFIG

def get_bypass_geofencing():
    """Check if geofencing should be bypassed (for testing)"""
    # Try to get from environment first, default to the variable in this file
    env_bypass = os.environ.get('BYPASS_GEOFENCING', '').lower()
    if env_bypass in ('true', '1', 'yes'):
        return True
    elif env_bypass in ('false', '0', 'no'):
        return False
    return BYPASS_GEOFENCING
