import os
from datetime import timedelta
from pathlib import Path
from urllib.parse import quote_plus
from dotenv import load_dotenv

# Local development historically used backend/.env, while Docker Compose and
# the product root use products/crm/.env. Preserve backend/.env as the local
# override and fill only missing values from the product-level file. Real
# process/container environment variables remain authoritative.
CONFIG_DIR = Path(__file__).resolve().parent
load_dotenv(CONFIG_DIR / ".env")
load_dotenv(CONFIG_DIR.parent / ".env")

RETIRED_GROQ_MODELS = {
    "llama-3.3-70b-versatile": "openai/gpt-oss-120b",
    "llama-3.1-8b-instant": "openai/gpt-oss-20b",
}

INSECURE_SECRET_VALUES = {
    "",
    "dev-secret",
    "dev-jwt-secret",
    "secret",
    "change-me",
    "changeme",
    "replace-me",
    "replace_with_a_random_secret",
    "replace_with_a_different_random_secret",
}


def validate_security_secrets(settings):
    """Fail startup when session-signing secrets are missing or predictable."""
    secret_key = str(settings.get("SECRET_KEY") or "").strip()
    jwt_secret_key = str(settings.get("JWT_SECRET_KEY") or "").strip()
    invalid = []

    if secret_key.lower() in INSECURE_SECRET_VALUES:
        invalid.append("SECRET_KEY")
    if jwt_secret_key.lower() in INSECURE_SECRET_VALUES:
        invalid.append("JWT_SECRET_KEY")
    if secret_key and jwt_secret_key and secret_key == jwt_secret_key:
        invalid.append("SECRET_KEY and JWT_SECRET_KEY must be different")

    if invalid:
        raise RuntimeError(
            "Secure application secrets are required: " + ", ".join(invalid) + ". "
            "Set independent, randomly generated values before starting the CRM."
        )


def mysql_database_url():
    host = os.getenv("DB_HOST", "localhost")
    port = os.getenv("DB_PORT", "3306")
    user = os.getenv("DB_USER", "root")
    # Do not hardcode a default password; prefer explicit environment variable.
    password = quote_plus(os.getenv("DB_PASSWORD", ""))
    name = os.getenv("DB_NAME", "digidara_crm12")
    return f"mysql+pymysql://{user}:{password}@{host}:{port}/{name}"


class Config:
    MAX_CONTENT_LENGTH = max(1024, int(os.getenv("CRM_MAX_REQUEST_BYTES", str(10 * 1024 * 1024))))
    CUSTOMER_DOCUMENT_MAX_BYTES = max(1, int(os.getenv("CUSTOMER_DOCUMENT_MAX_BYTES", str(5 * 1024 * 1024))))
    CUSTOMER_DOCUMENT_DIR = os.getenv("CUSTOMER_DOCUMENT_DIR", "customer_documents")
    # There are deliberately no development fallbacks: silently using a known
    # value would let an attacker forge Flask sessions or JWTs.
    SECRET_KEY = os.getenv("SECRET_KEY", "")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "")
    # Access is short lived and may only be renewed inside the 30-minute
    # rolling session window.  A refresh token must never survive for days on
    # a shared CRM workstation.
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(minutes=int(os.getenv("JWT_ACCESS_TOKEN_MINUTES", "15")))
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(minutes=int(os.getenv("JWT_REFRESH_TOKEN_MINUTES", "30")))
    JWT_SESSION_POLICY = os.getenv("JWT_SESSION_POLICY", "idle-30-v1")
    JWT_TOKEN_LOCATION = ["headers", "cookies"]
    JWT_COOKIE_SECURE = os.getenv("JWT_COOKIE_SECURE", "1") == "1"
    JWT_COOKIE_SAMESITE = "Lax"
    JWT_COOKIE_CSRF_PROTECT = True
    JWT_ACCESS_COOKIE_PATH = "/api"
    JWT_REFRESH_COOKIE_PATH = "/api/auth"
    AUTH_LOGIN_RATE_LIMIT = os.getenv("AUTH_LOGIN_RATE_LIMIT", "5 per minute")
    AUTH_LOGIN_ACCOUNT_RATE_LIMIT = os.getenv("AUTH_LOGIN_ACCOUNT_RATE_LIMIT", AUTH_LOGIN_RATE_LIMIT)
    AUTH_LOGIN_IP_RATE_LIMIT = os.getenv("AUTH_LOGIN_IP_RATE_LIMIT", "30 per minute")
    AUTH_GOOGLE_START_RATE_LIMIT = os.getenv("AUTH_GOOGLE_START_RATE_LIMIT", "10 per minute")
    AUTH_SIGNUP_RATE_LIMIT = os.getenv("AUTH_SIGNUP_RATE_LIMIT", "5 per minute")
    AUTH_LOGIN_RATE_WINDOW_SECONDS = max(10, int(os.getenv("AUTH_LOGIN_RATE_WINDOW_SECONDS", "60")))
    AUTH_LOGIN_PROXY_HOPS = max(0, int(os.getenv("AUTH_LOGIN_PROXY_HOPS", "0")))
    # Per-user API throttles (LLM cost protection and bulk-export exfiltration).
    API_RATE_LIMITS_ENABLED = os.getenv("API_RATE_LIMITS_ENABLED", "1") == "1"
    AI_CHAT_RATE_LIMIT = os.getenv("AI_CHAT_RATE_LIMIT", "20 per minute")
    AI_CHAT_RATE_WINDOW_SECONDS = max(10, int(os.getenv("AI_CHAT_RATE_WINDOW_SECONDS", "60")))
    EXPORT_RATE_LIMIT = os.getenv("EXPORT_RATE_LIMIT", "5 per 10 minutes")
    EXPORT_RATE_WINDOW_SECONDS = max(10, int(os.getenv("EXPORT_RATE_WINDOW_SECONDS", "600")))
    # Optional ClamAV (clamd) scanning of customer documents. Empty disables it;
    # when set, uploads fail closed if the scanner is unreachable.
    CLAMD_HOST = os.getenv("CLAMD_HOST", "").strip()
    CLAMD_PORT = int(os.getenv("CLAMD_PORT", "3310"))
    CLAMD_TIMEOUT_SECONDS = float(os.getenv("CLAMD_TIMEOUT_SECONDS", "15"))
    CLAMD_FAIL_OPEN = os.getenv("CLAMD_FAIL_OPEN", "0") == "1"
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL") or mysql_database_url()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    BOT_DB_HOST = os.getenv("BOT_DB_HOST", os.getenv("DB_HOST", "localhost"))
    BOT_DB_PORT = int(os.getenv("BOT_DB_PORT", os.getenv("DB_PORT", "3306")))
    BOT_DB_USER = os.getenv("BOT_DB_USER", os.getenv("DB_USER", "root"))
    BOT_DB_PASSWORD = os.getenv("BOT_DB_PASSWORD", os.getenv("DB_PASSWORD", ""))
    BOT_DB_NAME = os.getenv("BOT_DB_NAME", "digidara_bot")
    # The legacy WhatsApp bot database has no tenant column. Access must be
    # explicitly assigned to exactly one CRM tenant; 0 keeps it disabled.
    WHATSAPP_BOT_CRM_TENANT_ID = max(0, int(os.getenv("WHATSAPP_BOT_CRM_TENANT_ID", "0")))
    WEBSITE_DB_HOST = os.getenv("WEBSITE_DB_HOST", os.getenv("DB_HOST", "localhost"))
    WEBSITE_DB_PORT = int(os.getenv("WEBSITE_DB_PORT", os.getenv("DB_PORT", "3306")))
    WEBSITE_DB_USER = os.getenv("WEBSITE_DB_USER", os.getenv("DB_USER", "root"))
    WEBSITE_DB_PASSWORD = os.getenv("WEBSITE_DB_PASSWORD", os.getenv("DB_PASSWORD", ""))
    WEBSITE_DB_NAME = os.getenv("WEBSITE_DB_NAME", "")
    # Website imports must fail closed when no tenant mapping is configured.
    # Defaulting to tenant 1 can route external customer data into the wrong
    # workspace on a newly restored or differently seeded database.
    _WEBSITE_CRM_TENANT_ID = os.getenv("WEBSITE_CRM_TENANT_ID", "").strip()
    WEBSITE_CRM_TENANT_ID = int(_WEBSITE_CRM_TENANT_ID) if _WEBSITE_CRM_TENANT_ID.isdigit() and int(_WEBSITE_CRM_TENANT_ID) > 0 else None
    CRM_INTEGRATION_API_KEY = os.getenv("CRM_INTEGRATION_API_KEY", "")
    CRM_INTEGRATION_SIGNING_SECRET = os.getenv("CRM_INTEGRATION_SIGNING_SECRET", "")
    # Shared login: must match People's PEOPLE_CRM_SSO_SECRET exactly. Empty
    # disables the /api/auth/sso endpoint entirely (opt-in infrastructure).
    PEOPLE_CRM_SSO_SECRET = os.getenv("PEOPLE_CRM_SSO_SECRET", "")
    GOOGLE_OIDC_ENABLED = os.getenv("GOOGLE_OIDC_ENABLED", "0") == "1"
    GOOGLE_TENANT_SIGNUP_ENABLED = os.getenv("GOOGLE_TENANT_SIGNUP_ENABLED", "0") == "1"
    GOOGLE_OIDC_CLIENT_ID = os.getenv("GOOGLE_OIDC_CLIENT_ID", "").strip()
    GOOGLE_OIDC_CLIENT_SECRET = os.getenv("GOOGLE_OIDC_CLIENT_SECRET", "").strip()
    GOOGLE_OIDC_REDIRECT_URI = os.getenv("GOOGLE_OIDC_REDIRECT_URI", "").strip()
    GOOGLE_OIDC_STATE_TTL_SECONDS = max(60, min(600, int(os.getenv("GOOGLE_OIDC_STATE_TTL_SECONDS", "300"))))
    CRM_ACCOUNT_FRONTEND_URL = os.getenv("CRM_ACCOUNT_FRONTEND_URL", "").rstrip("/")
    CRM_FRONTEND_URL = os.getenv("CRM_FRONTEND_URL", "http://localhost:5173").rstrip("/")
    INTEGRATION_ALLOWED_SOURCES = [
        value.strip().lower()
        for value in os.getenv("INTEGRATION_ALLOWED_SOURCES", "whatsapp,chatbot,website,google_form,voice_ai").split(",")
        if value.strip()
    ]
    CRM_AGENCY_ID = int(os.getenv("CRM_AGENCY_ID", "2"))
    # "Sync Voice AI Leads" / "Sync Chatbot Leads" buttons: CRM calling OUT
    # to trigger a manual delivery on that product's own side, using a
    # shared key (must match that product's own CRM_SYNC_TRIGGER_API_KEY
    # exactly) plus the specific tenant to sync -- each of those products
    # is multi-tenant, CRM is not, so CRM must say which tenant it means.
    # Empty URL disables that product's sync button entirely.
    VOICE_AI_SYNC_URL = os.getenv("VOICE_AI_SYNC_URL", "")
    # Public base for URLs CRM hands out (incoming lead webhook). The app serves
    # /api on the same host as the frontend, so that is the default.
    CRM_PUBLIC_API_URL = os.getenv("CRM_PUBLIC_API_URL", "") or os.getenv("CRM_FRONTEND_URL", "")
    VOICE_AI_SYNC_API_KEY = os.getenv("VOICE_AI_SYNC_API_KEY", "")
    VOICE_AI_SYNC_TENANT_ID = os.getenv("VOICE_AI_SYNC_TENANT_ID", "")
    # "Call via Voice AI" per-lead button. Reuses the same shared service key
    # as VOICE_AI_SYNC_API_KEY (both sides already trust it as "this really is
    # CRM"). CALL_CAMPAIGN_ID is a single default campaign for now -- there is
    # no cross-product campaign picker yet, so every triggered call uses it.
    VOICE_AI_CALL_URL = os.getenv("VOICE_AI_CALL_URL", "")
    VOICE_AI_CALL_CAMPAIGN_ID = os.getenv("VOICE_AI_CALL_CAMPAIGN_ID", "")
    # Tely IVR calling. API key (Tely Settings -> Integrations -> server key)
    # starts calls server-side; the webhook secret (Tely Settings -> Webhooks
    # (CRM)) verifies the X-Tely-Signature on call results Tely posts back.
    TELY_CALLS_URL = os.getenv("TELY_CALLS_URL", "https://tely.bizdara.com/api/v1/calls")
    TELY_API_KEY = os.getenv("TELY_API_KEY", "")
    TELY_WEBHOOK_SECRET = os.getenv("TELY_WEBHOOK_SECRET", "")
    # Second credential that unlocks the Super Admin console (generate with
    # scripts/set_super_admin_password.py). Unset = the console stays locked.
    SUPER_ADMIN_USERNAME = os.getenv("SUPER_ADMIN_USERNAME", "")
    SUPER_ADMIN_PASSWORD_HASH_B64 = os.getenv("SUPER_ADMIN_PASSWORD_HASH_B64", "")
    SUPER_ADMIN_UNLOCK_MINUTES = os.getenv("SUPER_ADMIN_UNLOCK_MINUTES", "30")
    CHATBOT_SYNC_URL = os.getenv("CHATBOT_SYNC_URL", "")
    CHATBOT_SYNC_API_KEY = os.getenv("CHATBOT_SYNC_API_KEY", "")
    CHATBOT_SYNC_TENANT_ID = os.getenv("CHATBOT_SYNC_TENANT_ID", "")
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
    OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-5.5")
    OPENAI_TIMEOUT_SECONDS = max(5, min(int(os.getenv("OPENAI_TIMEOUT_SECONDS", "20")), 60))
    GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
    GROQ_MODEL = RETIRED_GROQ_MODELS.get(
        os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
        os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
    )
    GROQ_FALLBACK_MODELS = [
        value.strip()
        for value in os.getenv("GROQ_FALLBACK_MODELS", "qwen/qwen3.6-27b,openai/gpt-oss-20b").split(",")
        if value.strip()
    ]
    # Provider usage is outside the CRM subscription. Keep rates at zero until
    # finance approves customer-facing per-unit prices (all values are paise).
    CRM_USAGE_WHATSAPP_PAISE_PER_MESSAGE = os.getenv("CRM_USAGE_WHATSAPP_PAISE_PER_MESSAGE", "0")
    CRM_USAGE_AI_PAISE_PER_REQUEST = os.getenv("CRM_USAGE_AI_PAISE_PER_REQUEST", "0")
    CRM_USAGE_VOICE_PAISE_PER_CALL = os.getenv("CRM_USAGE_VOICE_PAISE_PER_CALL", "0")
    AI_CHAT_MAX_CONVERSATIONS = int(os.getenv("AI_CHAT_MAX_CONVERSATIONS", "30"))
    AI_CHAT_MAX_MESSAGES_PER_CONVERSATION = int(os.getenv("AI_CHAT_MAX_MESSAGES_PER_CONVERSATION", "50"))
    # Tenant/user-scoped conversation memory. Relevant older turns are
    # retrieved locally; CRM content is never sent to an external memory store.
    AI_CHAT_CONTEXT_MESSAGES = int(os.getenv("AI_CHAT_CONTEXT_MESSAGES", "12"))
    # Mutations are proposals by default. This opt-in only applies to tools
    # explicitly classified safe; high/critical actions always require review.
    AI_CHAT_AUTO_EXECUTE_SAFE_WRITES = os.getenv("AI_CHAT_AUTO_EXECUTE_SAFE_WRITES", "false").lower() == "true"
    AI_FOLLOWUP_TEST_MODE = os.getenv("AI_FOLLOWUP_TEST_MODE", "0") == "1"
    AI_FOLLOWUP_TEST_HOT_MINUTES = int(os.getenv("AI_FOLLOWUP_TEST_HOT_MINUTES", "3"))
    AI_FOLLOWUP_TEST_WARM_MINUTES = int(os.getenv("AI_FOLLOWUP_TEST_WARM_MINUTES", "5"))
    AI_FOLLOWUP_TEST_COLD_MINUTES = int(os.getenv("AI_FOLLOWUP_TEST_COLD_MINUTES", "7"))
    AI_FOLLOWUP_SCHEDULER_INTERVAL_SECONDS = max(10, int(os.getenv("AI_FOLLOWUP_SCHEDULER_INTERVAL_SECONDS", "15")))
    WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN", "")
    WHATSAPP_ACCESS_TOKEN = os.getenv("WHATSAPP_ACCESS_TOKEN", "")
    WHATSAPP_PHONE_NUMBER_ID = os.getenv("WHATSAPP_PHONE_NUMBER_ID") or os.getenv("PHONE_NUMBER_ID", "")
    WHATSAPP_BUSINESS_ACCOUNT_ID = os.getenv("WHATSAPP_BUSINESS_ACCOUNT_ID", "")
    WHATSAPP_GRAPH_API_VERSION = os.getenv("WHATSAPP_GRAPH_API_VERSION", "v23.0")
    CRM_META_SIGNUP_ENABLED = os.getenv("CRM_META_SIGNUP_ENABLED", "0") == "1"
    CRM_META_APP_ID = os.getenv("CRM_META_APP_ID", "698441159664391")
    CRM_META_CONFIG_ID = os.getenv("CRM_META_CONFIG_ID", "1109732815045379")
    CRM_META_APP_SECRET = os.getenv("CRM_META_APP_SECRET", "")
    CRM_META_WEBHOOK_VERIFY_TOKEN = os.getenv("CRM_META_WEBHOOK_VERIFY_TOKEN", "")
    CRM_META_PUBLIC_URL = os.getenv("CRM_META_PUBLIC_URL", "https://crm.digidaraaibusiness.com")
    CRM_META_TOKEN_KEY = os.getenv("CRM_META_TOKEN_KEY", "")
    WHATSAPP_APP_ID = os.getenv("WHATSAPP_APP_ID", "")
    WHATSAPP_APP_SECRET = os.getenv("WHATSAPP_APP_SECRET", "")
    WHATSAPP_WEBHOOK_VERIFY_TOKEN = os.getenv("WHATSAPP_WEBHOOK_VERIFY_TOKEN") or os.getenv("VERIFY_TOKEN", "")
    CAMPAIGN_SEND_ENABLED = os.getenv("CAMPAIGN_SEND_ENABLED", "0") == "1"
    CAMPAIGN_REQUIRE_MARKETING_CONSENT = os.getenv("CAMPAIGN_REQUIRE_MARKETING_CONSENT", "1") == "1"
    CAMPAIGN_BATCH_SIZE = max(1, int(os.getenv("CAMPAIGN_BATCH_SIZE", "25")))
    CAMPAIGN_MAX_RETRIES = max(0, int(os.getenv("CAMPAIGN_MAX_RETRIES", "3")))
    CAMPAIGN_DELAY_MS = max(0, int(os.getenv("CAMPAIGN_DELAY_MS", "500")))
    CAMPAIGN_WORKER_INTERVAL_SECONDS = max(1, int(os.getenv("CAMPAIGN_WORKER_INTERVAL_SECONDS", "5")))
    CAMPAIGN_TEST_RECIPIENT_LIMIT = max(1, int(os.getenv("CAMPAIGN_TEST_RECIPIENT_LIMIT", "5")))
    CAMPAIGN_QUIET_HOURS_START = os.getenv("CAMPAIGN_QUIET_HOURS_START", "")
    CAMPAIGN_QUIET_HOURS_END = os.getenv("CAMPAIGN_QUIET_HOURS_END", "")
    CAMPAIGN_MEDIA_DIR = os.getenv("CAMPAIGN_MEDIA_DIR", "campaign_media")
    CAMPAIGN_MEDIA_MAX_BYTES = max(1024, int(os.getenv("CAMPAIGN_MEDIA_MAX_BYTES", str(5 * 1024 * 1024))))
    WHATSAPP_LEAD_TEMPLATE_NAME = os.getenv("WHATSAPP_LEAD_TEMPLATE_NAME", "lead_enquiry_acknowledgement")
    WHATSAPP_LEAD_ASSIGNMENT_TEMPLATE_NAME = os.getenv("WHATSAPP_LEAD_ASSIGNMENT_TEMPLATE_NAME", "staff_lead_assignment")
    WHATSAPP_CUSTOMER_TEMPLATE_NAME = os.getenv("WHATSAPP_CUSTOMER_TEMPLATE_NAME", "customer_conversion_welcome")
    WHATSAPP_COMMUNICATION_TEMPLATE_NAME = os.getenv("WHATSAPP_COMMUNICATION_TEMPLATE_NAME", "customer_communication_message")
    WHATSAPP_LEAD_COMMUNICATION_TEMPLATE_NAME = os.getenv("WHATSAPP_LEAD_COMMUNICATION_TEMPLATE_NAME") or WHATSAPP_COMMUNICATION_TEMPLATE_NAME
    WHATSAPP_AI_FOLLOWUP_TEMPLATE_NAME = os.getenv("WHATSAPP_AI_FOLLOWUP_TEMPLATE_NAME", "ai_lead_followup_message")
    WHATSAPP_LOGIN_OTP_TEMPLATE_NAME = os.getenv("WHATSAPP_LOGIN_OTP_TEMPLATE_NAME", "staff_login_otp")
    WHATSAPP_TEMPLATE_LANGUAGE = os.getenv("WHATSAPP_TEMPLATE_LANGUAGE", "en")
    WHATSAPP_LOGIN_OTP_URL_BUTTON_ENABLED = os.getenv("WHATSAPP_LOGIN_OTP_URL_BUTTON_ENABLED", "1") == "1"
    LOGIN_OTP_TTL_SECONDS = int(os.getenv("LOGIN_OTP_TTL_SECONDS", "300"))
    LOGIN_OTP_RESEND_SECONDS = int(os.getenv("LOGIN_OTP_RESEND_SECONDS", "60"))
    LOGIN_OTP_MAX_ATTEMPTS = int(os.getenv("LOGIN_OTP_MAX_ATTEMPTS", "5"))
    LOGIN_OTP_MAX_SENDS = max(1, int(os.getenv("LOGIN_OTP_MAX_SENDS", "3")))
    CRM_ACCOUNT_SMTP_HOST = os.getenv("CRM_ACCOUNT_SMTP_HOST", "")
    CRM_ACCOUNT_SMTP_PORT = os.getenv("CRM_ACCOUNT_SMTP_PORT", "")
    CRM_ACCOUNT_SMTP_USER = os.getenv("CRM_ACCOUNT_SMTP_USER", "")
    CRM_ACCOUNT_SMTP_PASS = os.getenv("CRM_ACCOUNT_SMTP_PASS", "")
    CRM_ACCOUNT_SMTP_FROM_EMAIL = os.getenv("CRM_ACCOUNT_SMTP_FROM_EMAIL", "")
    CRM_SELF_SERVICE_SIGNUP_ENABLED = os.getenv("CRM_SELF_SERVICE_SIGNUP_ENABLED", "1") == "1"
    SMTP_FROM_EMAIL = os.getenv("SMTP_FROM_EMAIL", "")
    CRM_SUPPORT_EMAIL = os.getenv("CRM_SUPPORT_EMAIL") or "support@digidaraaiagents.com"
    CRM_POLICIES_APPROVED = os.getenv("CRM_POLICIES_APPROVED", "0") == "1"
    SMTP_HOST = os.getenv("SMTP_HOST", "")
    SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USER = os.getenv("SMTP_USER") or os.getenv("GMAIL_ADDRESS", "")
    SMTP_PASS = os.getenv("SMTP_PASS") or os.getenv("GMAIL_APP_PASSWORD", "")
    GOOGLE_REVIEW_PLACE_ID = os.getenv("GOOGLE_REVIEW_PLACE_ID", "")
    GOOGLE_REVIEW_API_KEY = os.getenv("GOOGLE_REVIEW_API_KEY", "")
