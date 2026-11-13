import os
import re
import pymysql
import pymysql.cursors
from typing import Generator, Optional
from dotenv import load_dotenv

load_dotenv(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".env")), override=True)

# Load database configuration from environment
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_NAME", "digidara_voice_ai")
if not re.fullmatch(r"[A-Za-z0-9_]+", DB_NAME):
    raise RuntimeError("DB_NAME may contain only letters, numbers, and underscores")


def _ssl_config() -> Optional[dict]:
    """TLS config for a managed MySQL provider (RDS, PlanetScale, Aiven, ...).

    Local/self-hosted MySQL (the default, e.g. DB_HOST=localhost) needs
    none of this, so both env vars are opt-in and this returns None
    unchanged for that case. DB_SSL_CA points at a specific provider CA
    bundle when one is required; DB_SSL_REQUIRED=true alone uses certifi's
    public CA bundle, which covers providers (PlanetScale, most RDS setups)
    that terminate TLS with a publicly-trusted certificate.
    """
    ca_path = os.getenv("DB_SSL_CA", "").strip()
    if ca_path:
        return {"ca": ca_path}
    if (os.getenv("DB_SSL_REQUIRED", "") or "").strip().lower() in {"1", "true", "yes", "on"}:
        import certifi
        return {"ca": certifi.where()}
    return None


def init_db():
    """Initializes the MySQL database and creates tables if they do not exist.

    Assumes tenants/tenant_id terminology (Business Suite canonical model).
    An existing database created before 2026-09-05 still has the legacy
    organizations/organization_id names and MUST run
    migrations/20260905_tenant_terminology_up.sql before this code is
    deployed against it -- this function's own CREATE TABLE IF NOT EXISTS /
    ADD COLUMN IF NOT EXISTS checks look for `tenants` and `tenant_id` by
    name, so running them against an unmigrated database would create a
    second, empty `tenants` table alongside the real, populated
    `organizations` table instead of recognizing them as the same entity.
    """
    # Connect without a database name to create the database if it doesn't exist
    ssl_config = _ssl_config()
    conn = pymysql.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        **({"ssl": ssl_config} if ssl_config is not None else {}),
    )
    cursor = conn.cursor()
    cursor.execute(f"CREATE DATABASE IF NOT EXISTS {DB_NAME}")
    conn.commit()
    conn.close()

    # Connect to the created database to define tables
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tenants (
            id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(180) NOT NULL,
            slug VARCHAR(100) NOT NULL UNIQUE, status VARCHAR(30) NOT NULL DEFAULT 'active',
            plan_code VARCHAR(50) NOT NULL DEFAULT 'professional',
            monthly_call_limit INT NOT NULL DEFAULT 10000,
            data_retention_days INT NOT NULL DEFAULT 90,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
        )
    """)
    cursor.execute("""INSERT INTO tenants (id,name,slug) VALUES
        (1,'DigiDara Technologies','digidara') ON DUPLICATE KEY UPDATE name=VALUES(name)""")
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS app_users (
            id INT AUTO_INCREMENT PRIMARY KEY, tenant_id INT NOT NULL,
            email VARCHAR(190) NOT NULL, password_hash VARCHAR(255) NULL,
            full_name VARCHAR(150) NOT NULL, role_code VARCHAR(30) NOT NULL DEFAULT 'agent',
            is_active BOOLEAN NOT NULL DEFAULT TRUE, mfa_enabled BOOLEAN NOT NULL DEFAULT FALSE,
            failed_login_attempts INT NOT NULL DEFAULT 0, locked_until DATETIME NULL,
            last_login_at DATETIME NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            UNIQUE KEY uq_user_tenant_email (tenant_id,email)
        )
    """)
    # Forgot password: one-time reset links (only a SHA-256 of the token is
    # stored), and when the password last changed so older sign-in tokens stop
    # working after a reset.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS password_reset_tokens (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            token_hash CHAR(64) NOT NULL,
            expires_at DATETIME NOT NULL,
            used_at DATETIME NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE KEY uq_password_reset_token (token_hash),
            INDEX idx_password_reset_user (user_id)
        )
    """)
    cursor.execute("SHOW COLUMNS FROM app_users LIKE 'password_changed_at'")
    if not cursor.fetchone():
        cursor.execute("ALTER TABLE app_users ADD COLUMN password_changed_at DATETIME NULL")
    # Canonical Business Suite membership model. Voice AI's auth still
    # resolves a user's active tenant from app_users.tenant_id unchanged;
    # this table makes multi-tenant membership representable later without
    # a further migration (see migrations/20260905_tenant_terminology_up.sql).
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tenant_memberships (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            tenant_id INT NOT NULL,
            role_code VARCHAR(30) NOT NULL,
            status VARCHAR(30) NOT NULL DEFAULT 'active',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            UNIQUE KEY uq_membership_user_tenant (user_id, tenant_id),
            INDEX idx_membership_tenant (tenant_id),
            FOREIGN KEY (user_id) REFERENCES app_users(id) ON DELETE CASCADE,
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE CASCADE
        )
    """)
    cursor.execute("""
        INSERT IGNORE INTO tenant_memberships (user_id, tenant_id, role_code, status)
        SELECT id, tenant_id, role_code, 'active' FROM app_users
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS assistant_chat_messages (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            tenant_id INT NOT NULL DEFAULT 1,
            user_id INT NOT NULL,
            role VARCHAR(20) NOT NULL,
            message TEXT NOT NULL,
            page_path VARCHAR(255) NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_assistant_chat_user_created (user_id,created_at)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS customers (
            id INT AUTO_INCREMENT PRIMARY KEY,
            tenant_id INT NOT NULL,
            name VARCHAR(100) NOT NULL,
            email VARCHAR(100) NOT NULL,
            phone VARCHAR(20),
            language VARCHAR(50) NULL,
            investigated_course VARCHAR(255) NULL,
            internship_or_course VARCHAR(100) NULL,
            course_duration VARCHAR(100) NULL,
            source VARCHAR(20) NOT NULL DEFAULT 'outbound',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE KEY uq_customer_tenant_email (tenant_id,email)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS campaigns (
            id INT AUTO_INCREMENT PRIMARY KEY,
            tenant_id INT NOT NULL,
            campaign_name VARCHAR(255) NOT NULL,
            objective TEXT NOT NULL,
            ai_prompt TEXT NOT NULL,
            status VARCHAR(30) NOT NULL DEFAULT 'active',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS conversations (
            id INT AUTO_INCREMENT PRIMARY KEY,
            customer_id INT NOT NULL,
            call_sid VARCHAR(255) NULL,
            event_id VARCHAR(255) NULL UNIQUE,
            speaker VARCHAR(20) NOT NULL,
            message TEXT NOT NULL,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # A DID is the tenant boundary for an inbound call.  The campaign link is
    # deliberately retained: it lets inbound calls reuse the established
    # Realtime prompt, knowledge, transcript and qualification pipeline.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS receptionists (
            id INT AUTO_INCREMENT PRIMARY KEY,
            tenant_id INT NOT NULL,
            name VARCHAR(100) NOT NULL,
            enabled BOOLEAN NOT NULL DEFAULT TRUE,
            business_name VARCHAR(255) NOT NULL,
            phone_number VARCHAR(40) NOT NULL,
            phone_number_normalized VARCHAR(32) NOT NULL,
            greeting TEXT NULL,
            default_language VARCHAR(20) NOT NULL DEFAULT 'english',
            allowed_languages JSON NULL,
            scenario VARCHAR(50) NOT NULL DEFAULT 'general_msme',
            campaign_id INT NOT NULL,
            callback_enabled BOOLEAN NOT NULL DEFAULT TRUE,
            appointment_enabled BOOLEAN NOT NULL DEFAULT FALSE,
            human_handoff_enabled BOOLEAN NOT NULL DEFAULT FALSE,
            human_transfer_number VARCHAR(40) NULL,
            business_hours VARCHAR(500) NULL,
            after_hours_message TEXT NULL,
            fallback_message TEXT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            UNIQUE KEY uq_receptionist_did (phone_number_normalized),
            INDEX idx_receptionist_tenant (tenant_id),
            FOREIGN KEY (campaign_id) REFERENCES campaigns(id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS call_logs (
            id INT AUTO_INCREMENT PRIMARY KEY,
            customer_id INT NOT NULL,
            campaign_id INT NOT NULL,
            tenant_id INT NOT NULL,
            call_sid VARCHAR(255),
            status VARCHAR(50) NOT NULL,
                duration INT DEFAULT 0,
                transcript TEXT NULL,
                summary TEXT NULL,
                stt_confidence_avg FLOAT NULL,
                tts_provider VARCHAR(40) DEFAULT 'openai',
                stt_provider VARCHAR(40) NULL,
                llm_provider VARCHAR(40) NULL,
                voice_provider VARCHAR(40) NULL,
                realtime_model VARCHAR(100) NULL,
                transcription_model VARCHAR(100) NULL,
                avg_response_latency_ms INT NULL,
            sheet_url VARCHAR(500) NULL,
            sheet_row INT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (customer_id) REFERENCES customers (id),
            FOREIGN KEY (campaign_id) REFERENCES campaigns (id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS customer_memory (
            id INT AUTO_INCREMENT PRIMARY KEY,
            customer_id INT NOT NULL UNIQUE,
            name VARCHAR(100) NULL,
            intent TEXT NULL,
            previous_questions TEXT NULL,
            lead_status VARCHAR(50) NULL,
            summary TEXT NULL,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (customer_id) REFERENCES customers (id) ON DELETE CASCADE
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS lead_qualifications (
            id INT AUTO_INCREMENT PRIMARY KEY,
            call_log_id INT NOT NULL,
            customer_id INT NOT NULL,
            extracted_name VARCHAR(100) NULL,
            extracted_phone VARCHAR(50) NULL,
            company VARCHAR(255) NULL,
            requirement TEXT NULL,
            budget VARCHAR(100) NULL,
            timeline VARCHAR(100) NULL,
            lead_score INT DEFAULT 0,
            qualification VARCHAR(20) DEFAULT 'unqualified',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (call_log_id) REFERENCES call_logs (id) ON DELETE CASCADE,
            FOREIGN KEY (customer_id) REFERENCES customers (id) ON DELETE CASCADE
        )
    """)
    
    # Check and add columns in case the table already existed without them
    cursor.execute("SHOW COLUMNS FROM customers")
    cust_columns = [col["Field"] for col in cursor.fetchall()]
    if "tenant_id" not in cust_columns:
        cursor.execute("ALTER TABLE customers ADD COLUMN tenant_id INT NOT NULL DEFAULT 1")
    cursor.execute("SHOW INDEX FROM customers")
    customer_indexes = cursor.fetchall()
    email_only_unique_indexes = {
        row["Key_name"] for row in customer_indexes
        if not row["Non_unique"] and row["Column_name"] == "email"
        and sum(1 for item in customer_indexes if item["Key_name"] == row["Key_name"]) == 1
    }
    for index_name in email_only_unique_indexes:
        if not re.fullmatch(r"[A-Za-z0-9_]+", index_name):
            raise RuntimeError("Unsafe customer index name")
        cursor.execute(f"ALTER TABLE customers DROP INDEX `{index_name}`")
    cursor.execute("SHOW INDEX FROM customers WHERE Key_name='uq_customer_tenant_email'")
    if not cursor.fetchone():
        cursor.execute(
            "CREATE UNIQUE INDEX uq_customer_tenant_email "
            "ON customers(tenant_id,email)"
        )
    if "consent_status" not in cust_columns:
        cursor.execute("ALTER TABLE customers ADD COLUMN consent_status VARCHAR(30) NOT NULL DEFAULT 'unknown'")
    if "consent_at" not in cust_columns:
        cursor.execute("ALTER TABLE customers ADD COLUMN consent_at DATETIME NULL")
    if "do_not_call" not in cust_columns:
        cursor.execute("ALTER TABLE customers ADD COLUMN do_not_call BOOLEAN NOT NULL DEFAULT FALSE")
    if "deleted_at" not in cust_columns:
        cursor.execute("ALTER TABLE customers ADD COLUMN deleted_at DATETIME NULL")
    if "language" not in cust_columns:
        cursor.execute("ALTER TABLE customers ADD COLUMN language VARCHAR(50) NULL")
    if "investigated_course" not in cust_columns:
        cursor.execute("ALTER TABLE customers ADD COLUMN investigated_course VARCHAR(255) NULL")
    if "internship_or_course" not in cust_columns:
        cursor.execute("ALTER TABLE customers ADD COLUMN internship_or_course VARCHAR(100) NULL")
    if "course_duration" not in cust_columns:
        cursor.execute("ALTER TABLE customers ADD COLUMN course_duration VARCHAR(100) NULL")
    if "custom_fields" not in cust_columns:
        cursor.execute("ALTER TABLE customers ADD COLUMN custom_fields JSON NULL")
    customers_source_just_added = "source" not in cust_columns
    if customers_source_just_added:
        # Which channel first brought this customer in -- 'inbound' (they
        # called a receptionist DID) or 'outbound' (added manually, via a
        # campaign sheet, or called as part of a campaign). Set explicitly
        # at creation time going forward (app/api/plivo.py for inbound; the
        # column default covers every other, outbound, creation path).
        # Backfilling existing rows needs call_logs.call_direction, which
        # this same function only guarantees exists further down (see
        # customers_source_just_added below) -- a customer's own campaign_id
        # is NOT a safe signal on its own: a receptionist's campaign_id is
        # reused for its prompt/config, but the very same campaign can also
        # run real outbound dials, so "used a receptionist's campaign"
        # wrongly caught genuine outbound customers too.
        cursor.execute("ALTER TABLE customers ADD COLUMN source VARCHAR(20) NOT NULL DEFAULT 'outbound'")

    cursor.execute("SHOW COLUMNS FROM campaigns")
    campaign_columns = [col["Field"] for col in cursor.fetchall()]
    if "tenant_id" not in campaign_columns:
        cursor.execute("ALTER TABLE campaigns ADD COLUMN tenant_id INT NOT NULL DEFAULT 1")
    if "status" not in campaign_columns:
        cursor.execute(
            "ALTER TABLE campaigns ADD COLUMN status VARCHAR(30) NOT NULL DEFAULT 'active'"
        )
    cursor.execute("SHOW INDEX FROM campaigns WHERE Key_name='idx_campaign_status'")
    if not cursor.fetchone():
        cursor.execute(
            "CREATE INDEX idx_campaign_status ON campaigns(tenant_id,status)"
        )

    cursor.execute("SHOW COLUMNS FROM call_logs")
    columns = [col["Field"] for col in cursor.fetchall()]
    if "tenant_id" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN tenant_id INT NOT NULL DEFAULT 1")
    if "consent_verified" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN consent_verified BOOLEAN NOT NULL DEFAULT FALSE")
    if "recording_retention_until" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN recording_retention_until DATETIME NULL")
    cursor.execute("SHOW INDEX FROM call_logs WHERE Key_name='idx_call_retention' ")
    if not cursor.fetchone():
        cursor.execute("CREATE INDEX idx_call_retention ON call_logs(tenant_id,recording_retention_until)")
    cursor.execute("""
        UPDATE call_logs l
        JOIN tenants t ON t.id=l.tenant_id
        SET l.recording_retention_until=DATE_ADD(l.created_at, INTERVAL t.data_retention_days DAY)
        WHERE l.recording_retention_until IS NULL
    """)
    if "campaign_id" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN campaign_id INT NULL")
    if "status" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN status VARCHAR(50) NULL")
    if "call_status" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN call_status VARCHAR(50) NULL")
    if "lead_score" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN lead_score INT NULL")
    if "lead_status" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN lead_status VARCHAR(50) NULL")
    if "qualification" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN qualification VARCHAR(20) NULL DEFAULT 'unqualified'")
    if "quick_summary" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN quick_summary VARCHAR(500) NULL")
    else:
        cursor.execute("SHOW COLUMNS FROM call_logs LIKE 'quick_summary'")
        quick_summary_column = cursor.fetchone() or {}
        quick_summary_type = str(
            quick_summary_column.get("Type")
            or quick_summary_column.get("type")
            or ""
        ).lower()
        if quick_summary_type and "varchar(500)" not in quick_summary_type:
            cursor.execute("ALTER TABLE call_logs MODIFY COLUMN quick_summary VARCHAR(500) NULL")
    if "call_path" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN call_path VARCHAR(20) NULL DEFAULT 'gather'")
    if "duration" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN duration INT DEFAULT 0")
    if "transcript" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN transcript TEXT NULL")
    if "summary" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN summary TEXT NULL")
    if "stt_confidence_avg" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN stt_confidence_avg FLOAT NULL")
    if "tts_provider" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN tts_provider VARCHAR(40) DEFAULT 'openai'")
    if "stt_provider" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN stt_provider VARCHAR(40) NULL")
    if "llm_provider" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN llm_provider VARCHAR(40) NULL")
    if "voice_provider" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN voice_provider VARCHAR(40) NULL")
    if "realtime_model" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN realtime_model VARCHAR(100) NULL")
    if "transcription_model" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN transcription_model VARCHAR(100) NULL")
    if "avg_response_latency_ms" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN avg_response_latency_ms INT NULL")
    if "first_response_latency_ms" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN first_response_latency_ms INT NULL")
    if "maximum_response_latency_ms" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN maximum_response_latency_ms INT NULL")
    if "language" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN language VARCHAR(20) NOT NULL DEFAULT 'english'")
    if "realtime_voice" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN realtime_voice VARCHAR(100) NULL")
    else:
        # Custom OpenAI voice IDs can be longer than built-in voice names.
        cursor.execute("SHOW COLUMNS FROM call_logs LIKE 'realtime_voice'")
        realtime_voice_column = cursor.fetchone() or {}
        realtime_voice_type = str(
            realtime_voice_column.get("Type")
            or realtime_voice_column.get("type")
            or ""
        ).lower()
        if realtime_voice_type and "varchar(100)" not in realtime_voice_type:
            cursor.execute("ALTER TABLE call_logs MODIFY COLUMN realtime_voice VARCHAR(100) NULL")
    if "voice_style_profile" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN voice_style_profile VARCHAR(80) NULL")
    if "knowledge_profile" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN knowledge_profile VARCHAR(80) NULL")
    if "conversation_profile" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN conversation_profile VARCHAR(80) NULL")
    if "conversation_end_reason" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN conversation_end_reason VARCHAR(80) NULL")
    if "turn_gate_profile" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN turn_gate_profile VARCHAR(80) NULL")
    if "estimated_openai_cost_usd" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN estimated_openai_cost_usd DECIMAL(12,6) NOT NULL DEFAULT 0")
    if "estimated_twilio_cost_usd" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN estimated_twilio_cost_usd DECIMAL(12,6) NOT NULL DEFAULT 0")
    if "stream_sid" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN stream_sid VARCHAR(255) NULL")
        columns.append("stream_sid")
    if "recording_sid" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN recording_sid VARCHAR(255) NULL")
        columns.append("recording_sid")
    for name, definition in {
        "provider": "VARCHAR(32) NOT NULL DEFAULT 'plivo'",
        "provider_request_id": "VARCHAR(255) NULL",
        "provider_call_id": "VARCHAR(255) NULL",
        "provider_stream_id": "VARCHAR(255) NULL",
        "provider_recording_id": "VARCHAR(255) NULL",
        "provider_status": "VARCHAR(64) NULL",
        "stream_status": "VARCHAR(64) NULL",
        "correlation_id": "VARCHAR(64) NULL",
        "provider_metadata": "LONGTEXT NULL",
        "estimated_telephony_cost_usd": "DECIMAL(12,6) NOT NULL DEFAULT 0",
        "provider_bill_duration_seconds": "INT NOT NULL DEFAULT 0",
    }.items():
        if name not in columns:
            cursor.execute(f"ALTER TABLE call_logs ADD COLUMN {name} {definition}")
    cursor.execute("""UPDATE call_logs SET provider='twilio',provider_call_id=call_sid,
        provider_stream_id=stream_sid,provider_recording_id=recording_sid,
        estimated_telephony_cost_usd=estimated_twilio_cost_usd
        WHERE (provider IS NULL OR provider='' OR provider='plivo')
          AND (call_sid LIKE 'CA%' OR estimated_twilio_cost_usd > 0)""")
    cursor.execute("""CREATE TABLE IF NOT EXISTS provider_callback_events (
        id BIGINT AUTO_INCREMENT PRIMARY KEY,
        provider VARCHAR(32) NOT NULL,event_type VARCHAR(100) NOT NULL,
        event_key VARCHAR(255) NOT NULL,call_log_id INT NULL,payload LONGTEXT NULL,
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE KEY uq_provider_callback (provider,event_type,event_key),
        INDEX idx_provider_callback_call (call_log_id),
        FOREIGN KEY (call_log_id) REFERENCES call_logs(id) ON DELETE SET NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""")
    cursor.execute("SHOW INDEX FROM call_logs WHERE Key_name='uq_call_provider_id'")
    if not cursor.fetchone():
        cursor.execute(
            "CREATE UNIQUE INDEX uq_call_provider_id ON call_logs(provider,provider_call_id)"
        )
    cursor.execute("SHOW INDEX FROM call_logs WHERE Key_name='uq_call_correlation'")
    if not cursor.fetchone():
        cursor.execute(
            "CREATE UNIQUE INDEX uq_call_correlation ON call_logs(correlation_id)"
        )
    cursor.execute("SHOW INDEX FROM call_logs WHERE Key_name='idx_call_provider_request'")
    if not cursor.fetchone():
        cursor.execute(
            "CREATE INDEX idx_call_provider_request ON call_logs(provider,provider_request_id)"
        )
    if "failure_reason" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN failure_reason TEXT NULL")
    if "outcome" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN outcome VARCHAR(100) NULL")
    if "sheet_url" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN sheet_url VARCHAR(500) NULL")
    if "sheet_row" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN sheet_row INT NULL")
    if "created_at" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP")
    for name, definition in {
        "input_audio_tokens": "INT NOT NULL DEFAULT 0",
        "output_audio_tokens": "INT NOT NULL DEFAULT 0",
        "input_text_tokens": "INT NOT NULL DEFAULT 0",
        "output_text_tokens": "INT NOT NULL DEFAULT 0",
        "total_turns": "INT NOT NULL DEFAULT 0",
        "interruption_count": "INT NOT NULL DEFAULT 0",
        "false_turn_count": "INT NOT NULL DEFAULT 0",
        "recording_sid": "VARCHAR(255) NULL",
        "recording_status": "VARCHAR(40) NULL",
        "recording_duration_seconds": "INT NOT NULL DEFAULT 0",
        "recording_channels": "INT NOT NULL DEFAULT 2",
        "started_at": "TIMESTAMP NULL",
        "answered_at": "TIMESTAMP NULL",
        "completed_at": "TIMESTAMP NULL",
        "followup_time": "VARCHAR(5) NULL",
        "followup_timezone": "VARCHAR(64) NULL",
        "followup_status": "VARCHAR(20) NULL",
        "receptionist_id": "INT NULL",
        # Set to 'inbound' by app/api/plivo.py for a receptionist-answered
        # call; every other call (manual, campaign, sheet-driven) keeps the
        # default. This column already existed live but, until now, was
        # never declared here -- a fresh database never got it, so the
        # first real inbound call against one would fail with an unknown
        # column error at the UPDATE in plivo.py.
        "call_direction": "VARCHAR(20) NOT NULL DEFAULT 'outbound'",
    }.items():
        if name not in columns:
            cursor.execute(f"ALTER TABLE call_logs ADD COLUMN {name} {definition}")

    if customers_source_just_added:
        # Backfill for rows that existed before customers.source did. Must
        # run here, not in the customers block above -- call_direction is
        # only guaranteed to exist on call_logs as of the ADD COLUMN loop
        # just above this line.
        cursor.execute("""
            UPDATE customers c
            JOIN call_logs cl ON cl.customer_id = c.id AND cl.call_direction = 'inbound'
            SET c.source = 'inbound'
        """)
        # Customers who called in but whose call never got as far as a
        # call_logs row (e.g. the call failed before logging) have no
        # call_direction to match -- fall back to the name/email pattern
        # app/api/plivo.py has always used for auto-created inbound callers.
        cursor.execute("""
            UPDATE customers
            SET source = 'inbound'
            WHERE source = 'outbound'
              AND (name = 'Inbound caller' OR email LIKE 'inbound\\_%@phone.local')
        """)

    # A server restart or missed provider callback must never leave a call live forever.
    # Duration is the provider's billed talk time, never "time since the call
    # was created" -- that turned a 0-60 s call into 3-4 hours on Usage & Billing.
    cursor.execute("""UPDATE call_logs SET status='failed', call_status='failed',
        failure_reason=COALESCE(failure_reason,'Recovered stale call after missing final callback'),
        duration=COALESCE(provider_bill_duration_seconds, duration, 0)
        WHERE COALESCE(call_status,status) IN ('initiated','queued','ringing','in-progress','ongoing')
          AND created_at < NOW() - INTERVAL 2 HOUR""")
    # Repair rows the old rule inflated (idempotent).
    cursor.execute("""UPDATE call_logs SET duration=COALESCE(provider_bill_duration_seconds,0)
        WHERE failure_reason='Recovered stale call after missing final callback'
          AND duration > COALESCE(provider_bill_duration_seconds,0)""")

    cursor.execute("SHOW COLUMNS FROM conversations")
    conversation_columns = [col["Field"] for col in cursor.fetchall()]
    if "created_at" not in conversation_columns:
        cursor.execute("ALTER TABLE conversations ADD COLUMN created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP")
    if "call_sid" not in conversation_columns:
        cursor.execute("ALTER TABLE conversations ADD COLUMN call_sid VARCHAR(255) NULL AFTER customer_id")
    if "event_id" not in conversation_columns:
        cursor.execute("ALTER TABLE conversations ADD COLUMN event_id VARCHAR(255) NULL AFTER call_sid")
    cursor.execute("SHOW INDEX FROM conversations WHERE Key_name = 'uq_conversations_event_id'")
    if not cursor.fetchone():
        cursor.execute("ALTER TABLE conversations ADD UNIQUE INDEX uq_conversations_event_id (event_id)")
    cursor.execute("SHOW INDEX FROM conversations WHERE Key_name = 'idx_conversations_call_turns'")
    if not cursor.fetchone():
        cursor.execute("CREATE INDEX idx_conversations_call_turns ON conversations (call_sid, id)")
    cursor.execute("UPDATE conversations SET speaker = 'user' WHERE speaker = 'customer'")

    cursor.execute("SHOW COLUMNS FROM customer_memory")
    memory_columns = [col["Field"] for col in cursor.fetchall()]
    if "name" not in memory_columns:
        cursor.execute("ALTER TABLE customer_memory ADD COLUMN name VARCHAR(100) NULL")
    if "intent" not in memory_columns:
        cursor.execute("ALTER TABLE customer_memory ADD COLUMN intent TEXT NULL")
    if "previous_questions" not in memory_columns:
        cursor.execute("ALTER TABLE customer_memory ADD COLUMN previous_questions TEXT NULL")
    if "lead_status" not in memory_columns:
        cursor.execute("ALTER TABLE customer_memory ADD COLUMN lead_status VARCHAR(50) NULL")
    if "summary" not in memory_columns:
        cursor.execute("ALTER TABLE customer_memory ADD COLUMN summary TEXT NULL")
    if "memory_summary" in memory_columns:
        cursor.execute("ALTER TABLE customer_memory MODIFY COLUMN memory_summary TEXT NULL")
    if "updated_at" not in memory_columns:
        cursor.execute("ALTER TABLE customer_memory ADD COLUMN updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP")
    if "created_at" not in memory_columns:
        cursor.execute("ALTER TABLE customer_memory ADD COLUMN created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP")

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS realtime_usage (
            id BIGINT AUTO_INCREMENT PRIMARY KEY, call_log_id INT NOT NULL,
            tenant_id INT NULL,
            model_name VARCHAR(100) NOT NULL, voice_name VARCHAR(100) NULL,
            input_audio_tokens INT NOT NULL DEFAULT 0, output_audio_tokens INT NOT NULL DEFAULT 0,
            input_text_tokens INT NOT NULL DEFAULT 0, output_text_tokens INT NOT NULL DEFAULT 0,
            cached_input_audio_tokens INT NOT NULL DEFAULT 0, cached_input_text_tokens INT NOT NULL DEFAULT 0,
            user_speech_seconds DECIMAL(10,2) NOT NULL DEFAULT 0,
            assistant_speech_seconds DECIMAL(10,2) NOT NULL DEFAULT 0,
            estimated_cost_usd DECIMAL(12,6) NOT NULL DEFAULT 0,
            usage_data JSON NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (call_log_id) REFERENCES call_logs(id) ON DELETE CASCADE,
            INDEX idx_usage_call (call_log_id)
        )
    """)
    cursor.execute("SHOW COLUMNS FROM realtime_usage LIKE 'voice_name'")
    usage_voice_column = cursor.fetchone() or {}
    usage_voice_type = str(
        usage_voice_column.get("Type") or usage_voice_column.get("type") or ""
    ).lower()
    if usage_voice_type and "varchar(100)" not in usage_voice_type:
        cursor.execute("ALTER TABLE realtime_usage MODIFY COLUMN voice_name VARCHAR(100) NULL")
    cursor.execute("SHOW COLUMNS FROM realtime_usage LIKE 'usage_data'")
    usage_data_column = cursor.fetchone() or {}
    usage_data_type = str(
        usage_data_column.get("Type") or usage_data_column.get("type") or ""
    ).lower()
    if usage_data_type and usage_data_type != "json":
        # Existing installs predate this table storing usage_data as native
        # JSON (it was LONGTEXT) -- every value written here has always been
        # json.dumps(...) output (see openai_realtime.py/usage_cost_service.py),
        # so this upgrade is safe and loses no data.
        cursor.execute("ALTER TABLE realtime_usage MODIFY COLUMN usage_data JSON NULL")
    cursor.execute("SHOW COLUMNS FROM realtime_usage")
    usage_columns = {column["Field"] for column in cursor.fetchall()}
    if "tenant_id" not in usage_columns:
        cursor.execute("ALTER TABLE realtime_usage ADD COLUMN tenant_id INT NULL AFTER call_log_id")
    # Backfill the explicit tenant key on historical usage rows. The join is
    # authoritative: callers never supply a tenant independently of call_logs.
    cursor.execute("""
        UPDATE realtime_usage ru
        JOIN call_logs l ON l.id=ru.call_log_id
        SET ru.tenant_id=l.tenant_id
        WHERE ru.tenant_id IS NULL
    """)
    cursor.execute("SELECT COUNT(*) AS missing FROM realtime_usage WHERE tenant_id IS NULL")
    if int((cursor.fetchone() or {}).get("missing") or 0):
        raise RuntimeError("Cannot enforce realtime_usage.tenant_id: legacy usage rows have no call tenant")
    # Keep this additive column nullable during the rollback window: the
    # previous application version inserts realtime_usage rows without it.
    # This version always supplies tenant_id, and the backfill above attributes
    # historical rows; a later contract migration can enforce NOT NULL.
    cursor.execute("SHOW INDEX FROM realtime_usage WHERE Key_name='idx_usage_tenant_created'")
    if not cursor.fetchone():
        cursor.execute("CREATE INDEX idx_usage_tenant_created ON realtime_usage(tenant_id,created_at)")
    for name in ("cached_input_audio_tokens", "cached_input_text_tokens"):
        if name not in usage_columns:
            cursor.execute(
                f"ALTER TABLE realtime_usage ADD COLUMN {name} "
                "INT NOT NULL DEFAULT 0"
            )
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS audit_logs (
            id BIGINT AUTO_INCREMENT PRIMARY KEY, tenant_id INT NOT NULL,
            actor_user_id INT NULL, action VARCHAR(100) NOT NULL,
            resource_type VARCHAR(80) NULL, resource_id VARCHAR(100) NULL,
            request_id VARCHAR(64) NULL, ip_address VARCHAR(45) NULL,
            user_agent VARCHAR(500) NULL, result VARCHAR(30) NOT NULL DEFAULT 'success',
            metadata_json JSON NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_audit_tenant_created (tenant_id,created_at)
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS shared_service_usage (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            tenant_id INT NOT NULL,
            provider VARCHAR(40) NOT NULL,
            service VARCHAR(60) NOT NULL,
            operation VARCHAR(60) NOT NULL,
            quantity DECIMAL(18,4) NOT NULL DEFAULT 1,
            unit VARCHAR(30) NOT NULL DEFAULT 'request',
            estimated_cost_usd DECIMAL(14,6) NULL,
            resource_type VARCHAR(60) NULL,
            resource_id VARCHAR(100) NULL,
            result VARCHAR(20) NOT NULL DEFAULT 'success',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_shared_usage_tenant_created (tenant_id,created_at),
            INDEX idx_shared_usage_provider_created (provider,created_at),
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS user_sessions (
            id BIGINT AUTO_INCREMENT PRIMARY KEY, user_id INT NOT NULL,
            refresh_token_hash CHAR(64) NOT NULL UNIQUE, expires_at DATETIME NOT NULL,
            revoked_at DATETIME NULL, ip_address VARCHAR(45) NULL,
            user_agent VARCHAR(500) NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_session_expiry (user_id,expires_at,revoked_at)
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS suppression_list (
            id BIGINT AUTO_INCREMENT PRIMARY KEY, tenant_id INT NOT NULL,
            phone_hash CHAR(64) NOT NULL, reason VARCHAR(100) NOT NULL DEFAULT 'customer_opt_out',
            source VARCHAR(80) NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE KEY uq_suppression_tenant_phone (tenant_id,phone_hash)
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS bulk_upload_rows (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            upload_id CHAR(36) NOT NULL, tenant_id INT NOT NULL, campaign_id INT NOT NULL,
            row_index INT NOT NULL, name VARCHAR(100) NULL, phone VARCHAR(30) NULL,
            language VARCHAR(20) NULL, investigated_course VARCHAR(255) NULL,
            internship_or_course VARCHAR(100) NULL, course_duration VARCHAR(100) NULL,
            status VARCHAR(30) NOT NULL DEFAULT '', source_filename VARCHAR(255) NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            UNIQUE KEY uq_upload_row (upload_id,row_index),
            INDEX idx_upload_status (upload_id,status),
            INDEX idx_upload_tenant (tenant_id,upload_id)
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS plivo_compliance_applications (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            tenant_id INT NOT NULL,
            plivo_compliance_id VARCHAR(64) NULL,
            status VARCHAR(30) NOT NULL DEFAULT 'pending',
            country_iso VARCHAR(5) NOT NULL DEFAULT 'IN',
            number_type VARCHAR(20) NOT NULL DEFAULT 'local',
            business_name VARCHAR(255) NULL, business_email VARCHAR(190) NULL,
            provisioned_number VARCHAR(30) NULL, subaccount_auth_id VARCHAR(64) NULL,
            raw_response LONGTEXT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            INDEX idx_compliance_tenant (tenant_id),
            INDEX idx_compliance_plivo_id (plivo_compliance_id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS knowledge_chunks (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            tenant_id INT NOT NULL,
            lang VARCHAR(5) NOT NULL DEFAULT 'en',
            collection VARCHAR(50) NOT NULL,
            doc_id VARCHAR(190) NOT NULL,
            chunk_index INT NOT NULL,
            chunk_text MEDIUMTEXT NOT NULL,
            metadata_json TEXT NULL,
            campaign_id INT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            UNIQUE KEY uq_tenant_doc_chunk (tenant_id, doc_id, chunk_index),
            INDEX idx_tenant_lang (tenant_id, lang)
        )
    """)
    # NULL = shared by every call; a campaign id = only that campaign's calls
    # (inbound receptionists use their linked campaign). See memory_kb.
    cursor.execute("SHOW COLUMNS FROM knowledge_chunks")
    if "campaign_id" not in [col["Field"] for col in cursor.fetchall()]:
        cursor.execute("ALTER TABLE knowledge_chunks ADD COLUMN campaign_id INT NULL")
    # Which calls a campaign is for (inbound answers a number, outbound dials
    # from it) and which of the tenant's numbers. Existing campaigns stay
    # outbound, which is all they could be before.
    cursor.execute("SHOW COLUMNS FROM campaigns")
    campaign_columns = [col["Field"] for col in cursor.fetchall()]
    if "call_direction" not in campaign_columns:
        cursor.execute(
            "ALTER TABLE campaigns ADD COLUMN call_direction VARCHAR(10) NOT NULL DEFAULT 'outbound'"
        )
    if "phone_number" not in campaign_columns:
        cursor.execute("ALTER TABLE campaigns ADD COLUMN phone_number VARCHAR(30) NULL")
    # Each tenant's own search vocabulary: a caller's word (often a Tamil-script
    # loanword like "ஆஃபர்") mapped to the words the tenant's documents use.
    # See app/livekit_agent/memory_kb.py `_tenant_synonyms`.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tenant_synonyms (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            tenant_id INT NOT NULL,
            lang VARCHAR(5) NOT NULL DEFAULT 'any',
            term VARCHAR(120) NOT NULL,
            expansion VARCHAR(500) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            UNIQUE KEY uq_tenant_synonym (tenant_id, lang, term),
            INDEX idx_tenant_synonym (tenant_id)
        )
    """)
    # Each tenant's branches / contact points: always given to the model in
    # full, never retrieved (call 238 missed the office address three times).
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tenant_branches (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            tenant_id INT NOT NULL,
            name VARCHAR(120) NOT NULL,
            city VARCHAR(80) NOT NULL,
            address VARCHAR(500) NOT NULL,
            phone VARCHAR(40) NULL,
            hours VARCHAR(200) NULL,
            map_url VARCHAR(500) NULL,
            sort_order INT NOT NULL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            INDEX idx_tenant_branch (tenant_id)
        )
    """)
    # Per-tenant custom customer fields ("Add fields" in the Add customer popup).
    # Values live in customers.custom_fields (JSON) keyed by field_key.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS customer_field_definitions (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            tenant_id INT NOT NULL,
            field_key VARCHAR(40) NOT NULL,
            label VARCHAR(60) NOT NULL,
            field_type VARCHAR(10) NOT NULL DEFAULT 'text',
            options JSON NULL,
            position INT NOT NULL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE KEY uq_customer_field (tenant_id, field_key),
            INDEX idx_customer_field_tenant (tenant_id)
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS crm_outbox_events (
            id BIGINT AUTO_INCREMENT PRIMARY KEY, tenant_id INT NOT NULL,
            event_key VARCHAR(190) NOT NULL UNIQUE, event_type VARCHAR(100) NOT NULL,
            external_id VARCHAR(100) NOT NULL, payload_json LONGTEXT NOT NULL,
            status VARCHAR(20) NOT NULL DEFAULT 'pending', attempt_count INT NOT NULL DEFAULT 0,
            last_error TEXT NULL, next_attempt_at DATETIME NULL, delivered_at DATETIME NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_crm_outbox_retry (status,next_attempt_at),
            INDEX idx_crm_outbox_tenant (tenant_id,created_at)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """)

    cursor.execute("SHOW COLUMNS FROM crm_outbox_events")
    outbox_columns = {row["Field"] for row in cursor.fetchall()}
    if "claim_token" not in outbox_columns:
        cursor.execute("ALTER TABLE crm_outbox_events ADD COLUMN claim_token CHAR(32) NULL")
    if "claim_until" not in outbox_columns:
        cursor.execute("ALTER TABLE crm_outbox_events ADD COLUMN claim_until DATETIME NULL")

    # Settings > Permissions: agent overrides of the default role access
    # (permissions_service). Only differences from the defaults are stored.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS role_permissions (
            tenant_id INT NOT NULL, role_code VARCHAR(20) NOT NULL,
            page_key VARCHAR(40) NOT NULL, action VARCHAR(40) NOT NULL,
            allowed TINYINT(1) NOT NULL,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            PRIMARY KEY (tenant_id, role_code, page_key, action)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """)

    # Outgoing lead webhook delivery log (webhook_service), tracked apart from
    # crm_outbox_events.status so the webhook and DigiDARA CRM never mark each
    # other's leads as sent. outbox_event_id is NULL only for test sends.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS webhook_deliveries (
            id BIGINT AUTO_INCREMENT PRIMARY KEY, tenant_id INT NOT NULL,
            outbox_event_id BIGINT NULL, is_test TINYINT(1) NOT NULL DEFAULT 0,
            status VARCHAR(20) NOT NULL, attempt_count INT NOT NULL DEFAULT 0,
            response_code INT NULL, last_error TEXT NULL,
            next_attempt_at DATETIME NULL, delivered_at DATETIME NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            UNIQUE KEY uq_webhook_delivery_event (outbox_event_id),
            INDEX idx_webhook_retry (status, next_attempt_at),
            INDEX idx_webhook_tenant (tenant_id, updated_at)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """)

    cursor.execute("SHOW COLUMNS FROM webhook_deliveries")
    webhook_columns = {row["Field"] for row in cursor.fetchall()}
    if "claim_token" not in webhook_columns:
        cursor.execute("ALTER TABLE webhook_deliveries ADD COLUMN claim_token CHAR(32) NULL")
    if "claim_until" not in webhook_columns:
        cursor.execute("ALTER TABLE webhook_deliveries ADD COLUMN claim_until DATETIME NULL")

    # Shared encrypted per-tenant credential envelope. Calendar OAuth relies
    # on this existing credential mechanism, so startup must create it too.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS api_credentials (
            id INT AUTO_INCREMENT PRIMARY KEY, tenant_id INT NOT NULL,
            provider VARCHAR(50) NOT NULL, credential_ciphertext LONGTEXT NOT NULL,
            key_version VARCHAR(50) NOT NULL, last_four VARCHAR(8) NULL,
            rotated_at DATETIME NULL, created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            UNIQUE KEY uq_tenant_provider (tenant_id,provider),
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """)

    # Google Calendar OAuth state is short lived, one-time use, and tenant
    # bound. Tokens themselves remain in encrypted api_credentials.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS calendar_oauth_states (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            tenant_id INT NOT NULL,
            state_hash CHAR(64) NOT NULL UNIQUE,
            expires_at DATETIME NOT NULL,
            used_at DATETIME NULL,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_calendar_oauth_tenant_expiry (tenant_id, expires_at),
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS appointments (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            tenant_id INT NOT NULL,
            customer_id INT NULL,
            lead_reference VARCHAR(100) NULL,
            call_log_id INT NULL,
            provider VARCHAR(50) NOT NULL,
            provider_event_id VARCHAR(255) NULL,
            calendar_id VARCHAR(255) NOT NULL,
            purpose VARCHAR(500) NOT NULL,
            start_time DATETIME NOT NULL,
            end_time DATETIME NOT NULL,
            timezone VARCHAR(100) NOT NULL,
            status VARCHAR(40) NOT NULL,
            idempotency_key VARCHAR(190) NOT NULL,
            proposal_id CHAR(36) NULL,
            confirmation_expires_at DATETIME NULL,
            failure_category VARCHAR(80) NULL,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            UNIQUE KEY uq_appointment_tenant_idempotency (tenant_id, idempotency_key),
            UNIQUE KEY uq_appointment_tenant_event (tenant_id, provider_event_id),
            UNIQUE KEY uq_appointment_tenant_proposal (tenant_id, proposal_id),
            INDEX idx_appointment_tenant_start (tenant_id, start_time),
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE CASCADE,
            FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE SET NULL,
            FOREIGN KEY (call_log_id) REFERENCES call_logs(id) ON DELETE SET NULL
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """)

    # Razorpay subscription billing. plans/subscriptions carry the full
    # lifecycle; tenants.subscription_status/current_period_end are a
    # denormalized copy kept in sync by the webhook handler so the per-call
    # entitlement check (telephony_service.start_outbound_call) never needs
    # an extra join on its hot path.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS plans (
            id INT AUTO_INCREMENT PRIMARY KEY,
            code VARCHAR(50) NOT NULL UNIQUE,
            name VARCHAR(100) NOT NULL,
            price_inr_paise INT NOT NULL,
            monthly_call_limit INT NOT NULL,
            seat_limit INT NOT NULL DEFAULT 1,
            razorpay_plan_id VARCHAR(64) NULL,
            is_active BOOLEAN NOT NULL DEFAULT TRUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
        )
    """)
    # Approved launch pricing (app/services/plan_service.PLAN_CATALOG):
    # Starter / Pro / Premium metered in AI call minutes.
    cursor.execute("SHOW COLUMNS FROM plans")
    plan_columns = [col["Field"] for col in cursor.fetchall()]
    for column, ddl in (
        ("monthly_minute_limit", "INT NULL"),
        ("overage_paise_per_min", "INT NULL"),
        ("campaign_limit", "INT NULL"),
        ("phone_number_limit", "INT NULL"),
        ("sort_order", "INT NOT NULL DEFAULT 0"),
    ):
        if column not in plan_columns:
            cursor.execute(f"ALTER TABLE plans ADD COLUMN {column} {ddl}")
    # Dedicated numbers are a paid add-on: a tenant may hold as many as it has
    # paid slots. Existing numbers are grandfathered in as slots.
    cursor.execute("SHOW COLUMNS FROM tenants LIKE 'phone_number_slots'")
    if not cursor.fetchone():
        cursor.execute("ALTER TABLE tenants ADD COLUMN phone_number_slots INT NOT NULL DEFAULT 0")
    cursor.execute(
        """UPDATE tenants t JOIN (SELECT tenant_id, COUNT(*) n FROM plivo_compliance_applications
               WHERE provisioned_number IS NOT NULL GROUP BY tenant_id) a ON a.tenant_id=t.id
           SET t.phone_number_slots=a.n WHERE t.phone_number_slots < a.n"""
    )
    # Paid dedicated-number slots (app/services/number_slot_service.py).
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS number_slots (
            id INT AUTO_INCREMENT PRIMARY KEY,
            tenant_id INT NOT NULL,
            source VARCHAR(20) NOT NULL,
            status VARCHAR(20) NOT NULL DEFAULT 'pending',
            razorpay_subscription_id VARCHAR(64) NULL UNIQUE,
            paid_until DATETIME NULL,
            cancel_at_period_end TINYINT(1) NOT NULL DEFAULT 0,
            reminder_sent_at DATETIME NULL,
            ended_at DATETIME NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_number_slots_tenant (tenant_id, status)
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS addon_plans (
            code VARCHAR(40) PRIMARY KEY,
            price_inr_paise INT NOT NULL,
            razorpay_plan_id VARCHAR(64) NULL
        )
    """)
    from app.services.plan_service import phone_number_price_paise
    number_price = phone_number_price_paise()
    cursor.execute(
        "INSERT INTO addon_plans (code, price_inr_paise) VALUES ('phone_number', %s) "
        "ON DUPLICATE KEY UPDATE razorpay_plan_id=IF(price_inr_paise<>VALUES(price_inr_paise),NULL,razorpay_plan_id), "
        "price_inr_paise=VALUES(price_inr_paise)",
        (number_price,),
    )
    # Slots counted on tenants.phone_number_slots before number_slots existed
    # become never-expiring 'legacy' slots, once.
    cursor.execute(
        "SELECT id, phone_number_slots FROM tenants t WHERE phone_number_slots > 0 "
        "AND NOT EXISTS (SELECT 1 FROM number_slots s WHERE s.tenant_id=t.id)"
    )
    for legacy in cursor.fetchall() or []:
        for _ in range(int(legacy["phone_number_slots"])):
            cursor.execute(
                "INSERT INTO number_slots (tenant_id, source, status) VALUES (%s, 'legacy', 'active')", (legacy["id"],)
            )
    # Extra-minute packs: one-time top-ups that add to the current month only.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS minute_topups (
            id INT AUTO_INCREMENT PRIMARY KEY,
            tenant_id INT NOT NULL,
            minutes INT NOT NULL,
            amount_paise INT NOT NULL DEFAULT 0,
            status VARCHAR(20) NOT NULL DEFAULT 'pending',
            source VARCHAR(20) NOT NULL DEFAULT 'razorpay',
            razorpay_order_id VARCHAR(64) NULL UNIQUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            paid_at DATETIME NULL,
            INDEX idx_minute_topups_tenant (tenant_id, status, paid_at)
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS subscription_button_checkouts (
            id INT AUTO_INCREMENT PRIMARY KEY,
            token_hash CHAR(64) NOT NULL UNIQUE,
            tenant_id INT NOT NULL,
            product VARCHAR(40) NOT NULL,
            expires_at DATETIME NOT NULL,
            binding VARCHAR(64) NULL UNIQUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_button_checkout_tenant (tenant_id,product,expires_at)
        )
    """)
    # Razorpay Payment Pages (app/services/payment_page_service.py): who opened
    # which page, and each captured payment applied at most once.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS payment_page_intents (
            id INT AUTO_INCREMENT PRIMARY KEY,
            tenant_id INT NOT NULL,
            user_id INT NULL,
            email VARCHAR(190) NOT NULL,
            product VARCHAR(40) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_payment_page_intents_email (email, product, created_at)
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS payment_page_payments (
            id INT AUTO_INCREMENT PRIMARY KEY,
            razorpay_payment_id VARCHAR(64) NOT NULL UNIQUE,
            product VARCHAR(40) NOT NULL,
            amount_paise INT NOT NULL DEFAULT 0,
            email VARCHAR(190) NULL,
            phone VARCHAR(40) NULL,
            status VARCHAR(20) NOT NULL DEFAULT 'unmatched',
            tenant_id INT NULL,
            paid_until DATETIME NULL,
            applied_at DATETIME NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_payment_page_payments_tenant (tenant_id, status)
        )
    """)
    cursor.execute("SHOW COLUMNS FROM tenants LIKE 'pricing_snapshot'")
    if not cursor.fetchone():
        cursor.execute("ALTER TABLE tenants ADD COLUMN pricing_snapshot JSON NULL")
        # Snapshot before replacing the catalogue. Run once, only when adding
        # this column, so later restarts cannot grandfather renewed accounts.
        cursor.execute("UPDATE tenants t JOIN plans p ON BINARY p.code=BINARY t.plan_code SET t.pricing_snapshot=JSON_OBJECT("
                       "'code',p.code,'seat_limit',p.seat_limit,'campaign_limit',p.campaign_limit,"
                       "'monthly_minute_limit',t.monthly_minute_limit,'overage_paise_per_min',p.overage_paise_per_min,"
                       "'bulk_calling',IF(p.code='starter',0,1),'paid_until',DATE_FORMAT(t.current_period_end,'%Y-%m-%d %H:%i:%s')) "
                       "WHERE t.plan_code IN ('starter','pro','premium') AND t.subscription_status='active' "
                       "AND t.current_period_end>UTC_TIMESTAMP()")

    from app.services.plan_service import PLAN_CATALOG, RETIRED_CODES
    for plan in PLAN_CATALOG:
        # A Razorpay plan's amount is fixed: if our price changed, its old
        # Razorpay plan no longer matches, so drop the link (scripts/
        # sync_razorpay_plans.py creates a new one at the new price).
        cursor.execute(
            "UPDATE plans SET razorpay_plan_id=NULL WHERE code=%s AND price_inr_paise<>%s",
            (plan["code"], plan["price_inr_paise"]),
        )
        cursor.execute(
            """INSERT INTO plans (code,name,price_inr_paise,monthly_call_limit,monthly_minute_limit,
                   overage_paise_per_min,seat_limit,campaign_limit,phone_number_limit,sort_order,is_active)
               VALUES (%s,%s,%s,0,%s,%s,%s,%s,%s,%s,TRUE)
               ON DUPLICATE KEY UPDATE name=VALUES(name), price_inr_paise=VALUES(price_inr_paise),
                   monthly_call_limit=0, monthly_minute_limit=VALUES(monthly_minute_limit),
                   overage_paise_per_min=VALUES(overage_paise_per_min), seat_limit=VALUES(seat_limit),
                   campaign_limit=VALUES(campaign_limit), phone_number_limit=VALUES(phone_number_limit),
                   sort_order=VALUES(sort_order), is_active=TRUE""",
            (plan["code"], plan["name"], plan["price_inr_paise"], plan["monthly_minute_limit"],
             plan["overage_paise_per_min"], plan["seat_limit"], plan["campaign_limit"],
             plan["phone_number_limit"], plan["sort_order"]),
        )
    # Retired plans stay for anyone already on them but are no longer sold.
    cursor.execute(
        f"UPDATE plans SET is_active=FALSE WHERE code IN ({','.join(['%s'] * len(RETIRED_CODES))})",
        RETIRED_CODES,
    )
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS subscriptions (
            id INT AUTO_INCREMENT PRIMARY KEY,
            tenant_id INT NOT NULL,
            plan_code VARCHAR(50) NOT NULL,
            razorpay_subscription_id VARCHAR(64) NULL UNIQUE,
            razorpay_customer_id VARCHAR(64) NULL,
            status VARCHAR(30) NOT NULL DEFAULT 'created',
            current_period_start DATETIME NULL,
            current_period_end DATETIME NULL,
            cancel_at_period_end BOOLEAN NOT NULL DEFAULT FALSE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            INDEX idx_subscriptions_tenant (tenant_id)
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS payment_webhook_events (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            razorpay_event_id VARCHAR(64) NOT NULL UNIQUE,
            event_type VARCHAR(100) NOT NULL,
            payload_json LONGTEXT NULL,
            processed_at TIMESTAMP NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("SHOW COLUMNS FROM tenants")
    tenant_columns = [col["Field"] for col in cursor.fetchall()]
    if "razorpay_customer_id" not in tenant_columns:
        cursor.execute("ALTER TABLE tenants ADD COLUMN razorpay_customer_id VARCHAR(64) NULL")
    if "subscription_status" not in tenant_columns:
        cursor.execute("ALTER TABLE tenants ADD COLUMN subscription_status VARCHAR(30) NOT NULL DEFAULT 'trialing'")
    if "current_period_start" not in tenant_columns:
        cursor.execute("ALTER TABLE tenants ADD COLUMN current_period_start DATETIME NULL")
    if "current_period_end" not in tenant_columns:
        cursor.execute("ALTER TABLE tenants ADD COLUMN current_period_end DATETIME NULL")
    # Minute allowance (NULL = workspace still counted in calls, as before).
    if "monthly_minute_limit" not in tenant_columns:
        cursor.execute("ALTER TABLE tenants ADD COLUMN monthly_minute_limit INT NULL")
    # Roles (besides admin) allowed to see customer details in the assistant.
    if "assistant_personal_data_roles" not in tenant_columns:
        cursor.execute("ALTER TABLE tenants ADD COLUMN assistant_personal_data_roles VARCHAR(100) NOT NULL DEFAULT ''")
    # Optional customer GSTIN / registered name for Razorpay invoices.
    if "billing_gstin" not in tenant_columns:
        cursor.execute("ALTER TABLE tenants ADD COLUMN billing_gstin VARCHAR(15) NULL")
    if "billing_legal_name" not in tenant_columns:
        cursor.execute("ALTER TABLE tenants ADD COLUMN billing_legal_name VARCHAR(200) NULL")
    cursor.execute("SHOW COLUMNS FROM assistant_chat_messages")
    if "cleared_at" not in [col["Field"] for col in cursor.fetchall()]:
        # Set by "New chat": the old conversation is kept but no longer replayed.
        cursor.execute("ALTER TABLE assistant_chat_messages ADD COLUMN cleared_at DATETIME NULL")

    # Pre-generated campaign Q&A bank: an LLM writes a bank of likely
    # question/answer pairs once, when a campaign is saved, grounded only in
    # that tenant's own approved knowledge (never invented fees/
    # guarantees). A live call matches the caller's actual question against
    # this bank (BM25, same mechanism as app/livekit_agent/memory_kb.py) and
    # speaks the pre-written answer directly on a good match, skipping live
    # LLM generation for exactly the questions campaigns see over and over
    # (fees, duration, mode, syllabus, admission process, ...) -- live
    # generation remains the fallback for anything that doesn't match well.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS campaign_qa_pairs (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            tenant_id INT NOT NULL,
            campaign_id INT NOT NULL,
            question_ta MEDIUMTEXT NOT NULL,
            question_en MEDIUMTEXT NOT NULL,
            answer_ta MEDIUMTEXT NOT NULL,
            answer_en MEDIUMTEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_campaign_qa_campaign (tenant_id, campaign_id)
        )
    """)

    # BUG-007: give every tenant-scoped table a foreign key to tenants(id)
    # (skips tables with orphan rows; never blocks startup).
    try:
        from app.database.tenant_foreign_keys import ensure_tenant_foreign_keys
        ensure_tenant_foreign_keys(cursor)
    except Exception as exc:
        print(f"[DB] tenant foreign keys not applied: {type(exc).__name__}: {exc}")

    conn.commit()
    conn.close()

def get_db_connection() -> pymysql.Connection:
    """Creates and returns a connection to the MySQL database with dict cursor factory."""
    ssl_config = _ssl_config()
    return pymysql.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
        cursorclass=pymysql.cursors.DictCursor,
        **({"ssl": ssl_config} if ssl_config is not None else {}),
    )

def get_db() -> Generator[pymysql.Connection, None, None]:
    """Dependency generator that yields a database connection and ensures it is closed after use."""
    conn = get_db_connection()
    try:
        yield conn
    finally:
        conn.close()
