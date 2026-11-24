import logging
import os
from datetime import datetime
from threading import Event, Thread
from flask import Flask, jsonify
from werkzeug.exceptions import RequestEntityTooLarge
from sqlalchemy import text
from config import Config, validate_security_secrets
from extensions import cors, db, jwt
from routes.auth import bp as auth_bp
from routes.account import bp as account_bp
from routes.ai_copilot import bp as ai_copilot_bp
from routes.ai_followups import bp as ai_followups_bp
from routes.ai_followups import process_due_followups
from routes.campaigns import bp as campaigns_bp
from routes.communication import bp as communication_bp
from routes.customers import bp as customers_bp
from routes.employees import bp as employees_bp
from routes.external_sources import bp as external_sources_bp
from routes.integrations import bp as integrations_bp
from routes.lead_calls import bp as lead_calls_bp
from routes.leads import bp as leads_bp
from routes.notifications import bp as notifications_bp
from routes.reports import bp as reports_bp
from routes.saved_views import bp as saved_views_bp
from routes.settings import bp as settings_bp
from routes.search import bp as search_bp
from routes.tasks import bp as tasks_bp
from routes.workflows import bp as workflows_bp
from routes.billing import bp as billing_bp, razorpay_bp
from routes.whatsapp_templates import bp as whatsapp_templates_bp
from routes.super_admin import bp as super_admin_bp
from routes.onboarding import bp as onboarding_bp
from permissions import PERMISSION_PAGES, PERMISSION_ROLES, default_allowed
from models import AuthSession, Role


MYSQL_REQUIRED_TABLES = {
    "whatsapp_connections",
    "account_tokens",
    "tenants",
    "tenant_sync_sources",
    "integration_receipts",
    "users",
    "role_permissions",
    "roles",
    "leads",
    "lead_calls",
    "ai_followup_history",
    "ai_followup_prompt_logs",
    "ai_followup_templates",
    "customers",
    "customer_notes",
    "customer_documents",
    "tasks",
    "campaigns",
    "campaign_recipients",
    "whatsapp_templates",
    "whatsapp_template_triggers",
    "whatsapp_template_audit_events",
    "whatsapp_template_media",
    "message_events",
    "message_logs",
    "communication_summaries",
    "meeting_invites",
    "activity_log",
    "notifications",
    "company_settings",
    "saved_views",
    "ai_interactions",
    "workflow_rules",
    "workflow_rule_runs",
    "login_otp_challenges",
    "auth_rate_limits",
    "auth_sessions",
    "user_identities",
    "oauth_login_transactions",
    "oauth_signup_transactions",
    "integrations",
    "crm_features",
    "crm_plan_features",
    "crm_plan_limits",
    "crm_tenant_usage",
    "crm_usage_transactions",
    "crm_subscription_history",
}


def is_sqlite(app):
    return app.config["SQLALCHEMY_DATABASE_URI"].startswith("sqlite")


# Every table that carries a tenant_id column.
TENANT_OWNED_TABLES = [
    "roles", "role_permissions",
    "users", "login_otp_challenges", "leads", "ai_followup_history",
    "ai_followup_templates", "ai_followup_prompt_logs", "customers",
    "customer_notes", "customer_documents", "tasks", "meeting_invites",
    "saved_views", "courses", "batches", "students", "ai_interactions",
    "ai_action_logs", "workflow_rules", "workflow_rule_runs", "campaigns",
    "campaign_recipients", "whatsapp_templates", "message_events",
    "whatsapp_template_triggers", "whatsapp_template_audit_events", "whatsapp_template_media",
    "message_logs", "communication_summaries", "activity_log",
    "notifications", "company_settings", "integrations",
    "user_identities", "oauth_login_transactions",
]


def ensure_tenant_columns(app):
    """Dev/test parity for the tenant-isolation rollout (see
    migrations/20260916_tenant_isolation.sql, which is what actually
    migrates a real MySQL database). Must run before anything else that
    inserts rows into a tenant-owned table.

    Fresh SQLite DB: db.create_all() already created every table with
    tenant_id NOT NULL straight from the models, so this is a no-op there
    beyond seeding the legacy tenant row. Pre-existing SQLite dev DB file
    that predates this change: adds the column with a DEFAULT so existing
    rows backfill to the legacy tenant automatically, matching what the
    real MySQL migration does by hand (add -> backfill -> not null).

    On MySQL, `tenants` is now a required table (see
    MYSQL_REQUIRED_TABLES/validate_mysql_schema), so by the time this
    runs the real migration has already added tenant_id to every table --
    the INSERT IGNORE here is just a harmless safety net.
    """
    with app.app_context():
        if is_sqlite(app):
            db.session.execute(text(
                "INSERT OR IGNORE INTO tenants (id, name, slug, status) VALUES (1, 'Digidara Legacy', 'digidara-legacy', 'active')"
            ))
            for table in TENANT_OWNED_TABLES:
                existing = {row[1] for row in db.session.execute(text(f"PRAGMA table_info({table})")).all()}
                if "tenant_id" not in existing:
                    db.session.execute(text(f"ALTER TABLE {table} ADD COLUMN tenant_id INTEGER NOT NULL DEFAULT 1"))
                else:
                    db.session.execute(text(f"UPDATE {table} SET tenant_id = 1 WHERE tenant_id IS NULL"))
        else:
            db.session.execute(text(
                "INSERT IGNORE INTO tenants (id, name, slug, status) VALUES (1, 'Digidara Legacy', 'digidara-legacy', 'active')"
            ))
        db.session.commit()


def validate_mysql_schema(app):
    if is_sqlite(app):
        return
    with app.app_context():
        existing = set(db.session.execute(text("SHOW TABLES")).scalars().all())
        missing = sorted(MYSQL_REQUIRED_TABLES - existing)
        if missing:
            raise RuntimeError(
                "MySQL schema is incomplete. Run backend/schema.sql in MySQL Workbench "
                f"against database '{app.config['SQLALCHEMY_DATABASE_URI'].rsplit('/', 1)[-1]}' "
                f"before starting the backend. Missing tables: {', '.join(missing)}"
            )
        scoped = set(db.session.execute(text(
            "SELECT TABLE_NAME FROM information_schema.COLUMNS "
            "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME IN ('roles', 'role_permissions') "
            "AND COLUMN_NAME = 'tenant_id'"
        )).scalars().all())
        if scoped != {"roles", "role_permissions"}:
            raise RuntimeError("Tenant role migration is required before starting the CRM: run migrations/20260925_tenant_roles_permissions.sql")


AUTOPAY_BILLING_COLUMNS = (
    ("tenants", "trial_ends_at", "DATETIME NULL"),
    ("tenants", "billing_issue_since", "DATETIME NULL"),
    ("tenants", "billing_gstin", "VARCHAR(15) NULL"),
    ("tenants", "billing_legal_name", "VARCHAR(190) NULL"),
    ("tenants", "billing_state", "VARCHAR(60) NULL"),
    ("crm_subscriptions", "razorpay_plan_id", "VARCHAR(64) NULL"),
    ("crm_subscriptions", "cycle", "VARCHAR(20) NOT NULL DEFAULT 'monthly'"),
    ("crm_subscriptions", "payment_method", "VARCHAR(20) NULL"),
    ("crm_subscriptions", "amount_paise", "INT NULL"),
    ("crm_subscriptions", "current_start", "DATETIME NULL"),
    ("crm_subscriptions", "start_at", "DATETIME NULL"),
    ("crm_subscriptions", "cancel_at_cycle_end", "TINYINT(1) NOT NULL DEFAULT 0"),
    ("crm_subscriptions", "replaces_subscription_id", "VARCHAR(64) NULL"),
    ("crm_subscriptions", "pending_since", "DATETIME NULL"),
    ("crm_subscriptions", "is_legacy", "TINYINT(1) NOT NULL DEFAULT 0"),
    ("crm_subscriptions", "scheduled_plan_code", "VARCHAR(40) NULL"),
    ("crm_subscriptions", "scheduled_change_at", "DATETIME NULL"),
    ("crm_subscriptions", "last_payment_error", "VARCHAR(255) NULL"),
    ("crm_subscriptions", "last_payment_failed_at", "DATETIME NULL"),
    ("crm_payment_events", "payload", "LONGTEXT NULL"),
    ("crm_payment_events", "processed_at", "DATETIME NULL"),
    ("crm_payment_events", "error", "VARCHAR(255) NULL"),
)


def ensure_autopay_billing_schema(app):
    """Runtime parity for migrations/20261125_razorpay_autopay.sql.

    Every request loads the Tenant model, so a deploy that ships before the
    migration would otherwise fail on unknown columns. This adds only the
    missing columns/table (never drops) and repeats the idempotent legacy
    backfill so pre-autopay subscriptions are always marked is_legacy.
    Concurrent containers may race on ALTER TABLE; a duplicate-column error is
    harmless and ignored.
    """
    with app.app_context():
        sqlite = is_sqlite(app)
        for table, column, definition in AUTOPAY_BILLING_COLUMNS:
            if sqlite:
                existing = {row[1] for row in db.session.execute(text(f"PRAGMA table_info({table})")).all()}
                sqlite_definition = (definition.replace("TINYINT(1)", "BOOLEAN")
                                     .replace("LONGTEXT", "TEXT"))
                statement = f"ALTER TABLE {table} ADD COLUMN {column} {sqlite_definition}"
            else:
                existing = set(db.session.execute(text(
                    "SELECT COLUMN_NAME FROM information_schema.COLUMNS "
                    "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = :table"
                ), {"table": table}).scalars().all())
                statement = f"ALTER TABLE {table} ADD COLUMN {column} {definition}"
            if existing and column not in existing:
                try:
                    db.session.execute(text(statement))
                    db.session.commit()
                except Exception:  # another container added it first
                    db.session.rollback()
        if not sqlite:
            db.session.execute(text("""
                CREATE TABLE IF NOT EXISTS crm_billing_payments (
                  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
                  tenant_id INT UNSIGNED NOT NULL,
                  razorpay_subscription_id VARCHAR(64) NULL,
                  razorpay_payment_id VARCHAR(80) NOT NULL,
                  razorpay_invoice_id VARCHAR(80) NULL,
                  amount_paise INT NOT NULL,
                  plan_code VARCHAR(40) NULL,
                  period_start DATETIME NULL,
                  period_end DATETIME NULL,
                  invoice_url VARCHAR(500) NULL,
                  paid_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                  PRIMARY KEY (id),
                  UNIQUE KEY uq_crm_billing_payments_payment (razorpay_payment_id),
                  KEY idx_crm_billing_payments_tenant (tenant_id, paid_at),
                  KEY idx_crm_billing_payments_invoice (razorpay_invoice_id),
                  CONSTRAINT fk_crm_billing_payments_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE CASCADE
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            """))
        db.session.execute(text(
            "UPDATE crm_subscriptions SET is_legacy = 1 WHERE razorpay_plan_id IS NULL AND is_legacy = 0"
        ))
        db.session.execute(text(
            "UPDATE tenants SET trial_ends_at = current_period_end WHERE subscription_status = 'trialing' "
            "AND trial_ends_at IS NULL AND current_period_end IS NOT NULL"
        ))
        db.session.commit()
    from services import billing_config
    billing_config.log_configuration_problems(app.logger)


def ensure_payment_page_intent_table(app):
    """Create the additive hosted-payment ledger during rolling deployments."""
    if is_sqlite(app):
        return
    with app.app_context():
        db.session.execute(text("""
            CREATE TABLE IF NOT EXISTS crm_payment_page_intents (
              id INT UNSIGNED NOT NULL AUTO_INCREMENT,
              tenant_id INT UNSIGNED NOT NULL,
              user_id INT UNSIGNED NULL,
              email VARCHAR(190) NOT NULL,
              plan_code VARCHAR(40) NOT NULL,
              extra_user_count INT NOT NULL DEFAULT 0,
              status VARCHAR(30) NOT NULL DEFAULT 'pending',
              razorpay_payment_id VARCHAR(80) NULL,
              amount_paise INT NULL,
              created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
              paid_at DATETIME NULL,
              PRIMARY KEY (id),
              UNIQUE KEY uq_crm_payment_page_intents_payment (razorpay_payment_id),
              KEY idx_crm_payment_page_intent_email (email, status, created_at),
              KEY idx_crm_payment_page_intent_tenant (tenant_id, created_at),
              KEY idx_crm_payment_page_intent_user (user_id),
              CONSTRAINT fk_crm_payment_page_intents_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE CASCADE,
              CONSTRAINT fk_crm_payment_page_intents_user FOREIGN KEY (user_id) REFERENCES users(id) ON UPDATE CASCADE ON DELETE SET NULL
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """))
        db.session.commit()


def ensure_tenant_recycle_bin_columns(app):
    """Add soft-delete metadata without requiring downtime during rollout."""
    with app.app_context():
        if is_sqlite(app):
            existing = {row[1] for row in db.session.execute(text("PRAGMA table_info(tenants)")).all()}
            if "deleted_at" not in existing:
                db.session.execute(text("ALTER TABLE tenants ADD COLUMN deleted_at DATETIME NULL"))
        else:
            existing = set(db.session.execute(text("""
                SELECT COLUMN_NAME
                FROM information_schema.COLUMNS
                WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'tenants'
            """)).scalars().all())
            if "deleted_at" not in existing:
                db.session.execute(text("ALTER TABLE tenants ADD COLUMN deleted_at DATETIME NULL AFTER extra_user_count"))
        db.session.commit()


def remove_legacy_course_defaults():
    legacy = {"genai course", "python full stack", "ai training"}
    rows = db.session.execute(text("SELECT id, course_name_options FROM company_settings")).mappings().all()
    for row in rows:
        current = [item.strip() for item in str(row["course_name_options"] or "").splitlines() if item.strip()]
        cleaned = [item for item in current if item.casefold() not in legacy]
        if cleaned != current:
            db.session.execute(
                text("UPDATE company_settings SET course_name_options = :options WHERE id = :id"),
                {"options": "\n".join(cleaned), "id": row["id"]},
            )


def ensure_company_settings_columns(app):
    if not is_sqlite(app):
        with app.app_context():
            lock_name = "digidara_crm_company_settings_schema"
            lock_connection = db.engine.connect()
            try:
                acquired = lock_connection.execute(
                    text("SELECT GET_LOCK(:lock_name, 30)"),
                    {"lock_name": lock_name},
                ).scalar()
                if acquired != 1:
                    raise RuntimeError("Timed out waiting for the company settings schema lock.")

                existing = set(db.session.execute(text("""
                    SELECT COLUMN_NAME
                    FROM information_schema.COLUMNS
                    WHERE TABLE_SCHEMA = DATABASE()
                      AND TABLE_NAME = 'company_settings'
                """)).scalars().all())
                mysql_columns = {
                    "employee_branch_options": "TEXT NULL",
                    "employee_department_options": "TEXT NULL",
                }
                for name, kind in mysql_columns.items():
                    if name not in existing:
                        db.session.execute(text(f"ALTER TABLE company_settings ADD COLUMN {name} {kind}"))
                db.session.execute(text("""
                    UPDATE company_settings
                    SET employee_branch_options = 'Coimbatore\nChennai\nBengaluru\nRemote'
                    WHERE employee_branch_options IS NULL OR employee_branch_options = ''
                """))
                db.session.execute(text("""
                    UPDATE company_settings
                    SET employee_department_options = 'Sales\nMarketing\nSupport\nManagement\nTraining\nOperations'
                    WHERE employee_department_options IS NULL OR employee_department_options = ''
                """))
                remove_legacy_course_defaults()
                db.session.commit()
            except Exception:
                db.session.rollback()
                raise
            finally:
                lock_connection.execute(
                    text("SELECT RELEASE_LOCK(:lock_name)"),
                    {"lock_name": lock_name},
                )
                lock_connection.close()
        return
    columns = {
        "about_crm": "TEXT",
        "whatsapp_phone_number_id": "TEXT",
        "gmail_address": "TEXT",
        "gmail_app_password": "TEXT",
        "google_review_place_id": "TEXT",
        "google_review_api_key": "TEXT",
        "course_name_options": "TEXT",
        "internship_name_options": "TEXT",
        "business_service_options": "TEXT",
        "employee_branch_options": "TEXT",
        "employee_department_options": "TEXT",
        "ai_followups_enabled": "INTEGER DEFAULT 0",
        "ai_followup_hot_interval_days": "INTEGER DEFAULT 2",
        "ai_followup_warm_interval_days": "INTEGER DEFAULT 4",
        "ai_followup_cold_interval_days": "INTEGER DEFAULT 5",
        "ai_followup_business_hours": "TEXT DEFAULT '09:00-18:00'",
        "ai_followup_working_days": "TEXT DEFAULT 'Mon,Tue,Wed,Thu,Fri,Sat'",
        "ai_followup_max_count": "INTEGER DEFAULT 10",
        "ai_followup_stop_after_no_response": "INTEGER DEFAULT 0",
        "ai_followup_preferred_channel": "TEXT DEFAULT 'WhatsApp'",
        "ai_followup_llm_model": "TEXT DEFAULT 'llama3-8b-8192'",
    }
    with app.app_context():
        existing = {row[1] for row in db.session.execute(text("PRAGMA table_info(company_settings)")).all()}
        for name, kind in columns.items():
            if name not in existing:
                db.session.execute(text(f"ALTER TABLE company_settings ADD COLUMN {name} {kind}"))
        db.session.execute(text("""
            UPDATE company_settings
            SET google_review_url = 'https://g.page/r/CXarerFSXX1qEBM/review'
            WHERE id = 1 AND (google_review_url IS NULL OR google_review_url = '' OR google_review_url = 'https://g.page/r/example')
        """))
        db.session.execute(text("""
            UPDATE company_settings
            SET internship_name_options = 'AI Internship
ML / Data Science
Web Development Internship'
            WHERE id = 1 AND (internship_name_options IS NULL OR internship_name_options = '')
        """))
        db.session.execute(text("""
            UPDATE company_settings
            SET business_service_options = 'AI Product Development
Digital Marketing
AI Consulting
Website Development
Software Development'
            WHERE id = 1 AND (business_service_options IS NULL OR business_service_options = '')
        """))
        db.session.execute(text("""
            UPDATE company_settings
            SET employee_branch_options = 'Coimbatore
Chennai
Bengaluru
Remote'
            WHERE employee_branch_options IS NULL OR employee_branch_options = ''
        """))
        db.session.execute(text("""
            UPDATE company_settings
            SET employee_department_options = 'Sales
Marketing
Support
Management
Training
Operations'
            WHERE employee_department_options IS NULL OR employee_department_options = ''
        """))
        remove_legacy_course_defaults()
        db.session.commit()


def ensure_integration_unique_scope(app):
    """Keep channel credentials unique within a workspace, not globally."""
    if is_sqlite(app):
        return

    with app.app_context():
        lock_name = "digidara_crm_integration_unique_scope"
        connection = db.engine.connect()
        acquired = False
        try:
            acquired = connection.execute(
                text("SELECT GET_LOCK(:lock_name, 30)"),
                {"lock_name": lock_name},
            ).scalar() == 1
            if not acquired:
                raise RuntimeError("Timed out waiting for the integrations schema lock.")

            index_names = set(connection.execute(text("""
                SELECT DISTINCT INDEX_NAME
                FROM information_schema.STATISTICS
                WHERE TABLE_SCHEMA = DATABASE()
                  AND TABLE_NAME = 'integrations'
            """)).scalars().all())

            if "uq_integrations_agency_type" in index_names:
                connection.execute(text(
                    "ALTER TABLE integrations DROP INDEX uq_integrations_agency_type"
                ))
            if "uq_integrations_tenant_agency_type" not in index_names:
                connection.execute(text("""
                    ALTER TABLE integrations
                    ADD UNIQUE KEY uq_integrations_tenant_agency_type
                        (tenant_id, agency_id, type)
                """))
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            if acquired:
                connection.execute(
                    text("SELECT RELEASE_LOCK(:lock_name)"),
                    {"lock_name": lock_name},
                )
            connection.close()


def ensure_lead_columns(app):
    if not is_sqlite(app):
        return
    columns = {
        "lead_category": "TEXT DEFAULT 'course'",
        "qualification": "TEXT",
        "program_duration": "TEXT",
        "course_name": "TEXT",
        "internship_name": "TEXT",
        "business_name": "TEXT",
        "business_requirement": "TEXT",
        "deal_value": "INTEGER DEFAULT 0",
        "probability": "INTEGER DEFAULT 10",
        "expected_close_date": "DATE",
        "lost_reason": "TEXT",
        "lost_reason_detail": "TEXT",
        "ai_score_factors": "TEXT",
        "ai_scored_at": "DATETIME",
        "ai_next_best_action": "TEXT",
        "ai_followup_enabled": "INTEGER DEFAULT 1",
        "ai_followup_paused_reason": "TEXT",
        "ai_preferred_channel": "TEXT",
        "ai_last_followup_at": "DATETIME",
        "ai_next_followup_at": "DATETIME",
        "ai_followup_count": "INTEGER DEFAULT 0",
        "ai_engagement_score": "INTEGER DEFAULT 0",
        "ai_followup_outcome": "TEXT",
        "ai_followup_stop_reason": "TEXT",
        "ai_followup_stopped_at": "DATETIME",
        "destination": "TEXT",
        "travel_date": "DATE",
        "marketing_opt_in": "INTEGER",
        "marketing_opt_in_at": "DATETIME",
        "marketing_opt_in_source": "TEXT",
        "whatsapp_opt_in": "INTEGER",
        "opted_out": "INTEGER NOT NULL DEFAULT 0",
        "opted_out_at": "DATETIME",
        "opted_out_reason": "TEXT",
        "last_marketing_message_at": "DATETIME",
    }
    with app.app_context():
        existing = {row[1] for row in db.session.execute(text("PRAGMA table_info(leads)")).all()}
        for name, kind in columns.items():
            if name not in existing:
                db.session.execute(text(f"ALTER TABLE leads ADD COLUMN {name} {kind}"))
        db.session.execute(text("UPDATE leads SET program_duration = NULL WHERE lead_category != 'internship'"))
        db.session.execute(text("""
            UPDATE leads
            SET source = CASE lower(source)
                WHEN 'website' THEN 'website'
                WHEN 'chatbot' THEN 'chatbot'
                WHEN 'whatsapp' THEN 'whatsapp'
                WHEN 'email' THEN 'email'
                WHEN 'inperson' THEN 'inperson'
                WHEN 'in person' THEN 'inperson'
                ELSE 'website'
            END
        """))
        db.session.commit()


def ensure_campaign_columns(app):
    if not is_sqlite(app):
        return
    columns = {
        "agency_id": "INTEGER",
        "template_name": "TEXT",
        "template_language": "TEXT",
        "template_category": "TEXT",
        "template_snapshot": "JSON",
        "variable_mapping": "JSON",
        "header_type": "TEXT",
        "media_id": "TEXT",
        "media_filename": "TEXT",
        "audience_type": "TEXT DEFAULT 'all'",
        "audience_filter": "JSON",
        "audience_snapshot": "JSON",
        "started_at": "DATETIME",
        "completed_at": "DATETIME",
        "paused_at": "DATETIME",
        "cancelled_at": "DATETIME",
        "total_count": "INTEGER NOT NULL DEFAULT 0",
        "eligible_count": "INTEGER NOT NULL DEFAULT 0",
        "queued_count": "INTEGER NOT NULL DEFAULT 0",
        "delivered_count": "INTEGER NOT NULL DEFAULT 0",
        "read_count": "INTEGER NOT NULL DEFAULT 0",
        "replied_count": "INTEGER NOT NULL DEFAULT 0",
        "failed_count": "INTEGER NOT NULL DEFAULT 0",
        "skipped_count": "INTEGER NOT NULL DEFAULT 0",
        "opted_out_count": "INTEGER NOT NULL DEFAULT 0",
        "updated_at": "DATETIME",
    }
    with app.app_context():
        existing = {row[1] for row in db.session.execute(text("PRAGMA table_info(campaigns)")).all()}
        for name, kind in columns.items():
            if name not in existing:
                db.session.execute(text(f"ALTER TABLE campaigns ADD COLUMN {name} {kind}"))
        db.session.commit()


def ensure_lead_integration_columns(app):
    columns = {
        "source_system": "TEXT" if is_sqlite(app) else "VARCHAR(40) NULL",
        "external_id": "TEXT" if is_sqlite(app) else "VARCHAR(190) NULL",
        "external_created_at": "DATETIME",
    }
    with app.app_context():
        if is_sqlite(app):
            existing = {row[1] for row in db.session.execute(text("PRAGMA table_info(leads)")).all()}
            for name, kind in columns.items():
                if name not in existing:
                    db.session.execute(text(f"ALTER TABLE leads ADD COLUMN {name} {kind}"))
            db.session.execute(text("DROP INDEX IF EXISTS uq_leads_source_external"))
            db.session.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS uq_leads_source_external ON leads(tenant_id, source_system, external_id)"))
        else:
            existing = set(db.session.execute(text("""
                SELECT COLUMN_NAME
                FROM information_schema.COLUMNS
                WHERE TABLE_SCHEMA = DATABASE()
                  AND TABLE_NAME = 'leads'
            """)).scalars().all())
            for name, kind in columns.items():
                if name not in existing:
                    db.session.execute(text(f"ALTER TABLE leads ADD COLUMN {name} {kind}"))
            indexed_columns = set(db.session.execute(text("""
                SELECT COLUMN_NAME
                FROM information_schema.STATISTICS
                WHERE TABLE_SCHEMA = DATABASE()
                  AND TABLE_NAME = 'leads'
                  AND INDEX_NAME = 'uq_leads_source_external'
            """)).scalars().all())
            if indexed_columns and "tenant_id" not in indexed_columns:
                db.session.execute(text("ALTER TABLE leads DROP KEY uq_leads_source_external"))
                indexed_columns = set()
            if not indexed_columns:
                db.session.execute(text("ALTER TABLE leads ADD UNIQUE KEY uq_leads_source_external (tenant_id, source_system, external_id)"))
        db.session.commit()


def ensure_task_planning_columns(app):
    if not is_sqlite(app):
        return
    columns = {
        "reminder_at": "DATETIME",
        "recurrence_rule": "TEXT",
        "recurrence_parent_id": "INTEGER",
        "recurrence_next_due": "DATE",
        "reminder_sent_at": "DATETIME",
        "meeting_invite_sent_at": "DATETIME",
        "dependency_task_id": "INTEGER",
        "meeting_start": "DATETIME",
        "meeting_end": "DATETIME",
        "meeting_location": "TEXT",
        "custom_fields_json": "TEXT",
    }
    with app.app_context():
        existing = {row[1] for row in db.session.execute(text("PRAGMA table_info(tasks)")).all()}
        for name, kind in columns.items():
            if name not in existing:
                db.session.execute(text(f"ALTER TABLE tasks ADD COLUMN {name} {kind}"))
        db.session.commit()
        customer_columns = {row[1] for row in db.session.execute(text("PRAGMA table_info(customers)")).all()}
        if customer_columns and "custom_fields_json" not in customer_columns:
            db.session.execute(text("ALTER TABLE customers ADD COLUMN custom_fields_json TEXT"))
            db.session.commit()


def ensure_user_access_columns(app):
    columns = {
        "login_id": "TEXT",
        "branch": "TEXT",
        "avatar_url": "TEXT",
        "welcome_email_sent_at": "DATETIME",
        "email_verified_at": "DATETIME",
        "email_verification_required": "INTEGER NOT NULL DEFAULT 0",
        "signup_method": "TEXT NOT NULL DEFAULT 'admin_created'",
        "terms_accepted_at": "DATETIME",
        "privacy_accepted_at": "DATETIME",
        "consent_version": "TEXT",
        "onboarding_state_json": "TEXT",
        "onboarding_completed_at": "DATETIME",
    }
    with app.app_context():
        if is_sqlite(app):
            existing = {row[1] for row in db.session.execute(text("PRAGMA table_info(users)")).all()}
            for name, kind in columns.items():
                if name not in existing:
                    db.session.execute(text(f"ALTER TABLE users ADD COLUMN {name} {kind}"))
            db.session.execute(text("""
                UPDATE users
                SET login_id = lower(substr(email, 1, instr(email, '@') - 1))
                WHERE login_id IS NULL OR login_id = ''
            """))
            db.session.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS uq_users_email ON users(email)"))
            db.session.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS uq_users_tenant_login_id ON users(tenant_id, login_id)"))
            signup_columns = {
                "consent_version": "TEXT NOT NULL DEFAULT '2026-09-29'",
                "consent_accepted_at": "DATETIME",
            }
            signup_existing = {row[1] for row in db.session.execute(text("PRAGMA table_info(oauth_signup_transactions)")).all()}
            for name, kind in signup_columns.items():
                if name not in signup_existing:
                    db.session.execute(text(f"ALTER TABLE oauth_signup_transactions ADD COLUMN {name} {kind}"))
            db.session.execute(text("""
                UPDATE oauth_signup_transactions
                SET consent_accepted_at = COALESCE(consent_accepted_at, created_at)
                WHERE consent_accepted_at IS NULL
            """))
        else:
            existing = set(db.session.execute(text("""
                SELECT COLUMN_NAME
                FROM information_schema.COLUMNS
                WHERE TABLE_SCHEMA = DATABASE()
                  AND TABLE_NAME = 'users'
            """)).scalars().all())
            mysql_columns = {
                "login_id": "VARCHAR(80) NULL",
                "branch": "VARCHAR(100) NULL",
                "avatar_url": "MEDIUMTEXT NULL",
                "welcome_email_sent_at": "DATETIME(6) NULL",
                "email_verified_at": "DATETIME(6) NULL",
                "email_verification_required": "TINYINT(1) NOT NULL DEFAULT 0",
                "signup_method": "VARCHAR(30) NOT NULL DEFAULT 'admin_created'",
                "terms_accepted_at": "DATETIME(6) NULL",
                "privacy_accepted_at": "DATETIME(6) NULL",
                "consent_version": "VARCHAR(30) NULL",
                "onboarding_state_json": "TEXT NULL",
                "onboarding_completed_at": "DATETIME(6) NULL",
            }
            for name, kind in mysql_columns.items():
                if name not in existing:
                    db.session.execute(text(f"ALTER TABLE users ADD COLUMN {name} {kind}"))
            signup_existing = set(db.session.execute(text("""
                SELECT COLUMN_NAME
                FROM information_schema.COLUMNS
                WHERE TABLE_SCHEMA = DATABASE()
                  AND TABLE_NAME = 'oauth_signup_transactions'
            """)).scalars().all())
            signup_columns = {
                "consent_version": "VARCHAR(30) NOT NULL DEFAULT '2026-09-29'",
                "consent_accepted_at": "DATETIME(6) NULL",
            }
            for name, kind in signup_columns.items():
                if name not in signup_existing:
                    db.session.execute(text(f"ALTER TABLE oauth_signup_transactions ADD COLUMN {name} {kind}"))
            db.session.execute(text("""
                UPDATE oauth_signup_transactions
                SET consent_accepted_at = COALESCE(consent_accepted_at, created_at)
                WHERE consent_accepted_at IS NULL
            """))
            db.session.execute(text("""
                ALTER TABLE oauth_signup_transactions
                MODIFY COLUMN consent_accepted_at DATETIME(6) NOT NULL
            """))
            has_index = db.session.execute(text("""
                SELECT 1
                FROM information_schema.STATISTICS
                WHERE TABLE_SCHEMA = DATABASE()
                  AND TABLE_NAME = 'users'
                  AND INDEX_NAME = 'uq_users_tenant_login_id'
                LIMIT 1
            """)).scalar()
            if not has_index:
                db.session.execute(text("ALTER TABLE users ADD UNIQUE KEY uq_users_tenant_login_id (tenant_id, login_id)"))
            has_email_index = db.session.execute(text("""
                SELECT 1
                FROM information_schema.STATISTICS
                WHERE TABLE_SCHEMA = DATABASE()
                  AND TABLE_NAME = 'users'
                  AND INDEX_NAME = 'uq_users_email'
                LIMIT 1
            """)).scalar()
            if not has_email_index:
                db.session.execute(text("ALTER TABLE users ADD UNIQUE KEY uq_users_email (email)"))
        db.session.commit()


def ensure_login_otp_delivery_columns(app):
    """Keep password login usable when an older database missed the email-fallback migration."""
    columns = {
        "delivery_channel": "TEXT NOT NULL DEFAULT 'whatsapp'",
        "recipient_hint": "TEXT",
    }
    with app.app_context():
        if is_sqlite(app):
            existing = {row[1] for row in db.session.execute(text("PRAGMA table_info(login_otp_challenges)")).all()}
        else:
            existing = set(db.session.execute(text("""
                SELECT COLUMN_NAME
                FROM information_schema.COLUMNS
                WHERE TABLE_SCHEMA = DATABASE()
                  AND TABLE_NAME = 'login_otp_challenges'
            """)).scalars().all())
            columns = {
                "delivery_channel": "VARCHAR(20) NOT NULL DEFAULT 'whatsapp'",
                "recipient_hint": "VARCHAR(190) NULL",
            }
        for name, kind in columns.items():
            if name not in existing:
                db.session.execute(text(f"ALTER TABLE login_otp_challenges ADD COLUMN {name} {kind}"))
        db.session.commit()


def ensure_customer_conversion_rules(app):
    if not is_sqlite(app):
        return
    with app.app_context():
        db.session.execute(text("""
            INSERT INTO customers (tenant_id, lead_id, name, phone, email, company, service, status, assigned_to, notes, created_at, updated_at)
            SELECT l.tenant_id, l.id, l.name, l.phone, l.email, COALESCE(l.company, l.business_name), l.service, 'active', l.assigned_to, l.notes, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
            FROM leads l
            WHERE l.status = 'won'
              AND NOT EXISTS (SELECT 1 FROM customers c WHERE c.lead_id = l.id)
        """))
        db.session.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS idx_customers_lead_unique ON customers(lead_id) WHERE lead_id IS NOT NULL"))
        db.session.commit()


def ensure_ai_chat_columns(app):
    columns = {
        "conversation_id": "VARCHAR(64)", "conversation_title": "VARCHAR(160)",
        "is_pinned": "INTEGER NOT NULL DEFAULT 0",
        "model": "VARCHAR(100)", "status": "VARCHAR(30) DEFAULT 'success'", "sources": "VARCHAR(255)",
        "response_format": "VARCHAR(30) DEFAULT 'summary'", "response_data": "TEXT", "row_count": "INTEGER DEFAULT 0",
    }
    with app.app_context():
        if is_sqlite(app):
            existing = {row[1] for row in db.session.execute(text("PRAGMA table_info(ai_interactions)")).all()}
        else:
            existing = set(db.session.execute(text("SELECT COLUMN_NAME FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'ai_interactions'")).scalars().all())
        for name, kind in columns.items():
            if name not in existing:
                db.session.execute(text(f"ALTER TABLE ai_interactions ADD COLUMN {name} {kind}"))
        db.session.execute(text("""
            UPDATE ai_interactions
            SET conversation_id = 'legacy-' || id,
                conversation_title = substr(trim(prompt), 1, 80)
            WHERE (conversation_id IS NULL OR conversation_id = '')
        """) if is_sqlite(app) else text("""
            UPDATE ai_interactions
            SET conversation_id = CONCAT('legacy-', id),
                conversation_title = LEFT(TRIM(prompt), 80)
            WHERE conversation_id IS NULL OR conversation_id = ''
        """))
        if is_sqlite(app):
            db.session.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_ai_interactions_conversation
                ON ai_interactions(user_id, conversation_id, created_at)
            """))
        else:
            has_index = db.session.execute(text("""
                SELECT 1
                FROM information_schema.STATISTICS
                WHERE TABLE_SCHEMA = DATABASE()
                  AND TABLE_NAME = 'ai_interactions'
                  AND INDEX_NAME = 'idx_ai_interactions_conversation'
                LIMIT 1
            """)).scalar()
            if not has_index:
                db.session.execute(text("""
                    ALTER TABLE ai_interactions
                    ADD KEY idx_ai_interactions_conversation (user_id, conversation_id, created_at)
                """))
        db.session.commit()


def ensure_ai_followup_columns(app):
    tables = {
        "ai_followup_history": {
            "final_message": "TEXT", "sequence_step": "INTEGER", "temperature_snapshot": "TEXT",
            "recipient_phone": "TEXT", "original_phone": "TEXT", "template_id": "INTEGER",
            "template_text": "TEXT", "generated_at": "DATETIME", "stopped_at": "DATETIME",
            "stopped_reason": "TEXT", "provider_message_id": "TEXT", "provider_status": "TEXT",
            "provider_response": "TEXT", "provider_error": "TEXT", "automation_mode": "TEXT DEFAULT 'automatic'",
            "response_received_at": "DATETIME", "claimed_at": "DATETIME",
        },
        "message_logs": {
            "recipient_phone": "TEXT", "provider_message_id": "TEXT", "provider_status": "TEXT",
            "provider_response": "TEXT", "error_message": "TEXT", "followup_id": "INTEGER",
        },
    }
    if not is_sqlite(app):
        return
    with app.app_context():
        for table_name, columns in tables.items():
            existing = {row[1] for row in db.session.execute(text(f"PRAGMA table_info({table_name})")).all()}
            for name, kind in columns.items():
                if name not in existing:
                    db.session.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {name} {kind}"))
        db.session.execute(text("CREATE INDEX IF NOT EXISTS idx_ai_followup_sequence ON ai_followup_history(temperature_snapshot, sequence_step)"))
        db.session.execute(text("CREATE INDEX IF NOT EXISTS idx_ai_followup_recipient ON ai_followup_history(recipient_phone)"))
        db.session.execute(text("CREATE INDEX IF NOT EXISTS idx_ai_followup_provider_message ON ai_followup_history(provider_message_id)"))
        db.session.execute(text("UPDATE company_settings SET ai_followup_max_count = 10 WHERE ai_followup_max_count IS NULL OR ai_followup_max_count = 6"))
        db.session.execute(text("UPDATE company_settings SET ai_followup_stop_after_no_response = 0 WHERE ai_followup_stop_after_no_response = 4"))
        db.session.commit()


def ensure_role_permissions(app):
    with app.app_context():
        if is_sqlite(app):
            existing = {row[1] for row in db.session.execute(text("PRAGMA table_info(role_permissions)")).all()}
            column_sql = {"updated_by": "INTEGER", "updated_at": "DATETIME"}
        else:
            existing = set(db.session.execute(text("SELECT COLUMN_NAME FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'role_permissions'")).scalars().all())
            column_sql = {"updated_by": "INT UNSIGNED NULL", "updated_at": "DATETIME NULL"}
        for name, kind in column_sql.items():
            if name not in existing:
                db.session.execute(text(f"ALTER TABLE role_permissions ADD COLUMN {name} {kind}"))
        db.session.commit()
        from models import Tenant
        if not is_sqlite(app):
            db.session.execute(text("SELECT id FROM tenants ORDER BY id LIMIT 1 FOR UPDATE")).first()
        tenant_ids = [tenant_id for (tenant_id,) in db.session.query(Tenant.id).all()]
        for tenant_id in tenant_ids:
            for key, label, description in (("admin", "Administrator", "Full CRM access"), ("staff", "Staff", "Standard employee access")):
                if not Role.query.filter_by(tenant_id=tenant_id, key=key).first():
                    db.session.add(Role(tenant_id=tenant_id, key=key, label=label, description=description, is_system=1, is_active=1))
        db.session.flush()
        if not is_sqlite(app):
            # Every web/worker process initializes the app independently. Lock a
            # stable seed row for this transaction so only one process computes
            # and inserts missing permissions at a time.
            db.session.execute(text("SELECT id FROM roles ORDER BY id LIMIT 1 FOR UPDATE")).first()
        configured_roles = [{"key": role.key, "tenant_id": role.tenant_id} for role in Role.query.filter(Role.is_active == 1).all()]
        existing_permissions = {
            tuple(row)
            for row in db.session.execute(text("SELECT tenant_id, role, page_key, action FROM role_permissions")).all()
        }
        insert_permission_sql = (
            "INSERT OR IGNORE INTO role_permissions "
            "(tenant_id, role, page_key, action, allowed, updated_by, updated_at) "
            "VALUES (:tenant_id, :role, :page_key, :action, :allowed, NULL, CURRENT_TIMESTAMP)"
            if is_sqlite(app)
            else
            "INSERT IGNORE INTO role_permissions "
            "(tenant_id, role, page_key, action, allowed, updated_by, updated_at) "
            "VALUES (:tenant_id, :role, :page_key, :action, :allowed, NULL, CURRENT_TIMESTAMP)"
        )
        for role in configured_roles:
            role_key = role["key"]
            for page in PERMISSION_PAGES:
                for action in page["actions"]:
                    permission_key = (role["tenant_id"], role_key, page["key"], action)
                    if permission_key in existing_permissions:
                        continue
                    # App creation happens independently in every Gunicorn worker.
                    # The MySQL transaction lock above serializes missing inserts;
                    # SQLite's conflict clause keeps repeated local setup idempotent.
                    db.session.execute(text(insert_permission_sql), {
                        "tenant_id": role["tenant_id"],
                        "role": role_key,
                        "page_key": page["key"],
                        "action": action,
                        "allowed": 1 if default_allowed(role_key, page["key"], action, role["tenant_id"]) else 0,
                    })
                    existing_permissions.add(permission_key)
        db.session.commit()


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    # Read signing keys for each app instance rather than relying on Config's
    # import-time snapshot. This also makes rotations effective on restart.
    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "")
    app.config["JWT_SECRET_KEY"] = os.getenv("JWT_SECRET_KEY", "")
    validate_security_secrets(app.config)
    app.url_map.strict_slashes = False

    @app.errorhandler(RequestEntityTooLarge)
    def request_too_large(_error):
        limit_mb = app.config["MAX_CONTENT_LENGTH"] / (1024 * 1024)
        return jsonify({"message": f"Request is too large. The maximum request size is {limit_mb:g} MB."}), 413

    db.init_app(app)
    jwt.init_app(app)
    import security
    security.init_app(app)

    @jwt.unauthorized_loader
    def missing_token(reason):
        return jsonify({"message": reason}), 401

    @jwt.invalid_token_loader
    def invalid_token(reason):
        return jsonify({"message": reason}), 422

    @jwt.expired_token_loader
    def expired_token(_jwt_header, _jwt_payload):
        return jsonify({"message": "The session has expired. Please sign in again."}), 401

    @jwt.revoked_token_loader
    def revoked_token(_jwt_header, _jwt_payload):
        return jsonify({"message": "This session is no longer active. Please sign in again."}), 401

    @jwt.token_in_blocklist_loader
    def token_is_revoked(_jwt_header, jwt_payload):
        session_id = str(jwt_payload.get("sid") or "")
        # Most unit tests create short-lived header tokens directly. Browser
        # sessions issued by auth routes always carry a server-side session.
        if app.config.get("TESTING") and not session_id:
            return False
        if not session_id:
            return True
        auth_session = db.session.get(AuthSession, session_id)
        return (
            not auth_session
            or auth_session.revoked_at is not None
            or auth_session.expires_at <= datetime.utcnow()
            or (
                jwt_payload.get("type") == "refresh"
                and auth_session.refresh_jti != jwt_payload.get("jti")
            )
        )
    cors_origins = ["http://localhost:5173", "http://127.0.0.1:5173"]
    cors_origins.extend(
        origin.strip().rstrip("/")
        for origin in os.getenv("CORS_ORIGINS", "").split(",")
        if origin.strip()
    )
    cors.init_app(
        app,
        resources={r"/api/*": {"origins": cors_origins}},
        supports_credentials=True,
    )

    for bp in [
        auth_bp, account_bp, leads_bp, lead_calls_bp, customers_bp, tasks_bp, campaigns_bp, communication_bp,
        notifications_bp, reports_bp, employees_bp, settings_bp, search_bp,
        saved_views_bp, ai_copilot_bp, ai_followups_bp,
        workflows_bp, integrations_bp, external_sources_bp,
        whatsapp_templates_bp, billing_bp, razorpay_bp, super_admin_bp, onboarding_bp,
    ]:
        app.register_blueprint(bp)

    @app.get("/api/health")
    def health():
        return jsonify({"ok": True, "app": "DigiDARA AI Powered CRM"})

    @app.get("/")
    def index():
        return jsonify({"ok": True, "app": "DigiDARA AI Powered CRM", "frontend": "http://localhost:5173"})

    if is_sqlite(app):
        with app.app_context():
            db.create_all()
        ensure_tenant_columns(app)
        ensure_company_settings_columns(app)
        ensure_lead_columns(app)
        ensure_campaign_columns(app)
        ensure_lead_integration_columns(app)
        ensure_task_planning_columns(app)
        ensure_user_access_columns(app)
        ensure_customer_conversion_rules(app)
    else:
        validate_mysql_schema(app)
        ensure_tenant_columns(app)
        ensure_company_settings_columns(app)
        ensure_lead_integration_columns(app)
        ensure_user_access_columns(app)
    ensure_integration_unique_scope(app)
    ensure_login_otp_delivery_columns(app)
    ensure_tenant_recycle_bin_columns(app)
    ensure_payment_page_intent_table(app)
    ensure_autopay_billing_schema(app)
    ensure_ai_chat_columns(app)
    ensure_ai_followup_columns(app)
    ensure_role_permissions(app)
    with app.app_context():
        from services.subscription_seed import seed_subscription_catalog
        from services.ai_followup_service import seed_sequence_templates
        seed_subscription_catalog()
        seed_sequence_templates()
        db.session.commit()

    return app


def start_local_followup_scheduler(app):
    if not app.config.get("AI_FOLLOWUP_TEST_MODE"):
        return None
    interval = int(app.config.get("AI_FOLLOWUP_SCHEDULER_INTERVAL_SECONDS") or 15)
    stop_event = Event()

    def worker():
        app.logger.warning(
            "AI follow-up LOCAL TEST MODE is active: hot=%sm, warm=%sm, cold=%sm",
            app.config["AI_FOLLOWUP_TEST_HOT_MINUTES"],
            app.config["AI_FOLLOWUP_TEST_WARM_MINUTES"],
            app.config["AI_FOLLOWUP_TEST_COLD_MINUTES"],
        )
        while not stop_event.wait(interval):
            with app.app_context():
                try:
                    result = process_due_followups(limit=25)
                    if any(result.values()):
                        app.logger.info("Local AI follow-up scheduler: %s", result)
                except Exception:
                    db.session.rollback()
                    app.logger.exception("Local AI follow-up scheduler failed")
                finally:
                    db.session.remove()

    Thread(target=worker, name="local-ai-followup-scheduler", daemon=True).start()
    return stop_event


app = None if os.getenv("DIGIDARA_SKIP_AUTO_APP") == "1" else create_app()


if __name__ == "__main__":
    if app is None:
        app = create_app()
    if os.getenv("CRM_SUPPRESS_ACCESS_LOG", "0") == "1":
        logging.getLogger("werkzeug").setLevel(logging.ERROR)
    debug = os.getenv("FLASK_DEBUG", "0") == "1"
    if not debug or os.getenv("WERKZEUG_RUN_MAIN") == "true":
        start_local_followup_scheduler(app)
    app.run(
        host=os.getenv("FLASK_HOST", "127.0.0.1"),
        port=int(os.getenv("FLASK_PORT", "5002")),
        debug=debug,
    )
