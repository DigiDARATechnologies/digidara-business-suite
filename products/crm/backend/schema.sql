-- ============================================================
-- DIGIDARA AI POWERED CRM - MYSQL WORKBENCH DATABASE SETUP
-- ============================================================
-- Run this full file in MySQL Workbench to create the database
-- used by the Flask + React CRM application.
--
-- Database/schema name: digidara_crm13
--
-- Backend .env format:
-- DB_HOST=localhost
-- DB_PORT=3306
-- DB_USER=root
-- DB_PASSWORD=YOUR_MYSQL_PASSWORD
-- DB_NAME=digidara_crm13
-- ============================================================

CREATE DATABASE IF NOT EXISTS digidara_crm13
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE digidara_crm13;

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

DROP TABLE IF EXISTS project_updates;
DROP TABLE IF EXISTS projects;
DROP TABLE IF EXISTS program_progress_updates;
DROP TABLE IF EXISTS program_enrollments;

-- Create order is parent tables first.

CREATE TABLE IF NOT EXISTS tenants (
    id         INT UNSIGNED NOT NULL AUTO_INCREMENT,
    name       VARCHAR(190) NOT NULL,
    slug       VARCHAR(190) NOT NULL,
    status     VARCHAR(20) NOT NULL DEFAULT 'active',
    plan_code  VARCHAR(40) NOT NULL DEFAULT 'premium',
    subscription_status VARCHAR(30) NOT NULL DEFAULT 'trialing',
    current_period_end DATETIME NULL,
    billing_exempt TINYINT(1) NOT NULL DEFAULT 0,
    billing_exemption_reason VARCHAR(190) NULL,
    extra_user_count INT NOT NULL DEFAULT 0,
    entitlement_version VARCHAR(30) NOT NULL DEFAULT 'legacy_v1',
    subscription_started_at DATETIME NULL,
    trial_ends_at DATETIME NULL,
    billing_issue_since DATETIME NULL,
    billing_gstin VARCHAR(15) NULL,
    billing_legal_name VARCHAR(190) NULL,
    billing_state VARCHAR(60) NULL,
    deleted_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    UNIQUE KEY uq_tenants_slug (slug)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS roles (
    id          INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id   INT UNSIGNED NOT NULL DEFAULT 1,
    `key`       VARCHAR(30) NOT NULL,
    label       VARCHAR(80) NOT NULL,
    description VARCHAR(255) NULL,
    is_system   TINYINT(1) NOT NULL DEFAULT 0,
    is_active   TINYINT(1) NOT NULL DEFAULT 1,
    created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    UNIQUE KEY uq_roles_tenant_key (tenant_id, `key`),
    CONSTRAINT fk_roles_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE CASCADE,
    KEY idx_roles_active_label (is_active, label),
    CONSTRAINT chk_roles_system CHECK (is_system IN (0, 1)),
    CONSTRAINT chk_roles_active CHECK (is_active IN (0, 1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Seed row so id=1 is a known, stable legacy tenant for any environment that runs this fresh-install script
INSERT IGNORE INTO tenants (id, name, slug, status, entitlement_version)
VALUES (1, 'Digidara Legacy', 'digidara-legacy', 'active', 'legacy_v1');

CREATE TABLE IF NOT EXISTS users (
    id              INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id       INT UNSIGNED NOT NULL,
    name            VARCHAR(150) NOT NULL,
    login_id        VARCHAR(80) NULL,
    email           VARCHAR(190) NOT NULL,
    phone           VARCHAR(40) NULL,
    password_hash   VARCHAR(255) NOT NULL,
    role            VARCHAR(30) NOT NULL DEFAULT 'staff',
    branch          VARCHAR(100) NULL,
    department      VARCHAR(80) NULL,
    avatar_initials VARCHAR(10) NULL,
    avatar_color    VARCHAR(20) NOT NULL DEFAULT '#534AB7',
    avatar_url      MEDIUMTEXT NULL,
    is_active       TINYINT(1) NOT NULL DEFAULT 1,
    is_primary_admin TINYINT(1) NOT NULL DEFAULT 0,
    created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_login      DATETIME NULL,
    welcome_email_sent_at DATETIME NULL,
    otp_secret      VARCHAR(255) NULL,
    otp_enabled     TINYINT(1) NOT NULL DEFAULT 1,
    email_verified_at DATETIME NULL,
    email_verification_required TINYINT(1) NOT NULL DEFAULT 0,
    signup_method   VARCHAR(30) NOT NULL DEFAULT 'admin_created',
    terms_accepted_at DATETIME(6) NULL,
    privacy_accepted_at DATETIME(6) NULL,
    consent_version VARCHAR(30) NULL,
    onboarding_state_json TEXT NULL,
    onboarding_completed_at DATETIME(6) NULL,

    PRIMARY KEY (id),
    KEY idx_users_tenant (tenant_id),
    CONSTRAINT fk_users_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    UNIQUE KEY uq_users_tenant_login_id (tenant_id, login_id),
    UNIQUE KEY uq_users_email (email),
    KEY idx_users_role (role),
    KEY idx_users_active (is_active),
    CONSTRAINT chk_users_is_active CHECK (is_active IN (0, 1)),
    CONSTRAINT chk_users_otp_enabled CHECK (otp_enabled IN (0, 1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS login_otp_challenges (
    id           VARCHAR(36) NOT NULL,
    tenant_id    INT UNSIGNED NOT NULL,
    user_id      INT UNSIGNED NOT NULL,
    otp_hash     CHAR(64) NOT NULL,
    expires_at   DATETIME NOT NULL,
    attempts     TINYINT UNSIGNED NOT NULL DEFAULT 0,
    max_attempts TINYINT UNSIGNED NOT NULL DEFAULT 5,
    last_sent_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    send_attempts SMALLINT UNSIGNED NOT NULL DEFAULT 0,
    delivery_status VARCHAR(20) NOT NULL DEFAULT 'pending',
      delivery_channel VARCHAR(20) NOT NULL DEFAULT 'whatsapp',
      recipient_hint VARCHAR(190) NULL,
    meta_message_id VARCHAR(190) NULL,
    consumed_at  DATETIME NULL,
    created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    KEY idx_login_otp_tenant (tenant_id),
    CONSTRAINT fk_login_otp_challenges_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    KEY idx_login_otp_user_created (user_id, created_at),
    KEY idx_login_otp_expires (expires_at),
    KEY idx_login_otp_delivery (delivery_status, created_at),
    CONSTRAINT fk_login_otp_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT chk_login_otp_attempts CHECK (attempts <= max_attempts)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS auth_rate_limits (
    bucket_hash CHAR(64) NOT NULL,
    scope       VARCHAR(16) NOT NULL,
    attempts    INT UNSIGNED NOT NULL DEFAULT 0,
    expires_at  DATETIME(6) NOT NULL,
    updated_at  DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),

    PRIMARY KEY (bucket_hash),
    KEY idx_auth_rate_limits_scope (scope),
    KEY idx_auth_rate_limits_expires (expires_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS auth_sessions (
    id                VARCHAR(36) NOT NULL,
    user_id           INT UNSIGNED NOT NULL,
    refresh_jti       VARCHAR(36) NOT NULL,
    expires_at        DATETIME(6) NOT NULL,
    last_refreshed_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    revoked_at        DATETIME(6) NULL,
    revoke_reason     VARCHAR(40) NULL,
    created_at        DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),

    PRIMARY KEY (id),
    UNIQUE KEY uq_auth_sessions_refresh_jti (refresh_jti),
    KEY idx_auth_sessions_user (user_id),
    KEY idx_auth_sessions_expires (expires_at),
    CONSTRAINT fk_auth_sessions_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS user_identities (
    id               INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id        INT UNSIGNED NOT NULL,
    user_id          INT UNSIGNED NOT NULL,
    provider         VARCHAR(30) NOT NULL,
    issuer           VARCHAR(255) NOT NULL,
    provider_subject VARCHAR(255) NOT NULL,
    provider_email   VARCHAR(190) NOT NULL,
    email_verified   TINYINT(1) NOT NULL DEFAULT 0,
    created_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    last_login_at    DATETIME NULL,

    PRIMARY KEY (id),
    UNIQUE KEY uq_user_identities_provider_subject (provider, issuer, provider_subject),
    UNIQUE KEY uq_user_identities_tenant_user_provider (tenant_id, user_id, provider),
    KEY idx_user_identities_tenant_email (tenant_id, provider_email),
    CONSTRAINT fk_user_identities_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_user_identities_user FOREIGN KEY (user_id) REFERENCES users(id) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT chk_user_identities_email_verified CHECK (email_verified IN (0, 1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS oauth_login_transactions (
    id          VARCHAR(36) NOT NULL,
    tenant_id   INT UNSIGNED NULL,
    provider    VARCHAR(30) NOT NULL,
    state_hash  CHAR(64) NOT NULL,
    nonce       VARCHAR(128) NOT NULL,
    return_path VARCHAR(255) NOT NULL DEFAULT '/dashboard',
    expires_at  DATETIME(6) NOT NULL,
    consumed_at DATETIME(6) NULL,
    created_at  DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),

    PRIMARY KEY (id),
    UNIQUE KEY uq_oauth_login_transactions_state (state_hash),
    KEY idx_oauth_login_transactions_tenant (tenant_id),
    KEY idx_oauth_login_transactions_expires (expires_at),
    CONSTRAINT fk_oauth_login_transactions_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS oauth_signup_transactions (
    id                VARCHAR(36) NOT NULL,
    provider          VARCHAR(30) NOT NULL,
    state_hash        CHAR(64) NOT NULL,
    nonce             VARCHAR(128) NOT NULL,
    organization_name VARCHAR(150) NOT NULL,
    consent_version   VARCHAR(30) NOT NULL DEFAULT '2026-09-29',
    consent_accepted_at DATETIME(6) NOT NULL,
    expires_at        DATETIME(6) NOT NULL,
    consumed_at       DATETIME(6) NULL,
    created_at        DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),

    PRIMARY KEY (id),
    UNIQUE KEY uq_oauth_signup_transactions_state (state_hash),
    KEY idx_oauth_signup_transactions_expires (expires_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS role_permissions (
    id        INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id INT UNSIGNED NOT NULL DEFAULT 1,
    role      VARCHAR(30) NOT NULL,
    page_key  VARCHAR(80) NOT NULL,
    action    VARCHAR(80) NOT NULL,
    allowed   TINYINT(1) NOT NULL DEFAULT 0,
    updated_by INT UNSIGNED NULL,
    updated_at DATETIME NULL,

    PRIMARY KEY (id),
    UNIQUE KEY uq_role_permissions_scope (tenant_id, role, page_key, action),
    KEY idx_role_permissions_tenant (tenant_id),
    KEY idx_role_permissions_role (role),
    KEY idx_role_permissions_page (page_key),
    KEY idx_role_permissions_updated (role, updated_at),
    CONSTRAINT chk_role_permissions_allowed CHECK (allowed IN (0, 1)),
    CONSTRAINT fk_role_permissions_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS leads (
    id                   INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id            INT UNSIGNED NOT NULL,
    name                 VARCHAR(150) NOT NULL,
    phone                VARCHAR(40) NOT NULL,
    email                VARCHAR(190) NULL,
    company              VARCHAR(190) NULL,
    service              VARCHAR(190) NOT NULL,
    lead_category        VARCHAR(30) NOT NULL DEFAULT 'course',
    lead_form_key        VARCHAR(40) NULL,
    qualification        VARCHAR(190) NULL,
    program_duration     VARCHAR(50) NULL,
    course_name          VARCHAR(190) NULL,
    internship_name      VARCHAR(190) NULL,
    business_name        VARCHAR(190) NULL,
    business_requirement VARCHAR(190) NULL,
    source               VARCHAR(30) NOT NULL DEFAULT 'website',
    tag                  VARCHAR(30) NOT NULL DEFAULT 'new',
    status               VARCHAR(30) NOT NULL DEFAULT 'new',
    deal_value           INT NOT NULL DEFAULT 0,
    probability          TINYINT UNSIGNED NOT NULL DEFAULT 10,
    expected_close_date  DATE NULL,
    lost_reason          VARCHAR(255) NULL,
    lost_reason_detail   TEXT NULL,
    assigned_to          INT UNSIGNED NULL,
    notes                TEXT NULL,
    lead_type            VARCHAR(120) NOT NULL DEFAULT 'Unclassified',
    lead_type_status     VARCHAR(30) NOT NULL DEFAULT 'pending',
    lead_type_error      VARCHAR(255) NULL,
    lead_type_classified_at DATETIME NULL,
    custom_fields_json   LONGTEXT NULL,
    ai_score             INT NULL,
    ai_reason            TEXT NULL,
    ai_score_factors     TEXT NULL,
    ai_scored_at         DATETIME NULL,
    ai_next_best_action  TEXT NULL,
    city                 VARCHAR(120) NULL,
    created_at           DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at           DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    last_contacted       DATETIME NULL,
    ai_followup_enabled  TINYINT(1) NOT NULL DEFAULT 1,
    ai_followup_paused_reason VARCHAR(255) NULL,
    ai_preferred_channel VARCHAR(40) NULL,
    ai_last_followup_at  DATETIME NULL,
    ai_next_followup_at  DATETIME NULL,
    ai_followup_count    INT NOT NULL DEFAULT 0,
    ai_engagement_score  TINYINT UNSIGNED NOT NULL DEFAULT 0,
    ai_followup_outcome  VARCHAR(80) NULL,
    ai_followup_stop_reason TEXT NULL,
    ai_followup_stopped_at DATETIME NULL,
    source_system        VARCHAR(40) NULL,
    source_channel       VARCHAR(20) NULL,
    external_id          VARCHAR(190) NULL,
    external_created_at  DATETIME NULL,
    destination          VARCHAR(190) NULL,
    travel_date          DATE NULL,
    marketing_opt_in     TINYINT(1) NULL,
    marketing_opt_in_at  DATETIME NULL,
    marketing_opt_in_source VARCHAR(80) NULL,
    whatsapp_opt_in      TINYINT(1) NULL,
    opted_out            TINYINT(1) NOT NULL DEFAULT 0,
    opted_out_at         DATETIME NULL,
    opted_out_reason     VARCHAR(255) NULL,
    last_marketing_message_at DATETIME NULL,

    PRIMARY KEY (id),
    KEY idx_leads_tenant (tenant_id),
    CONSTRAINT fk_leads_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    KEY idx_leads_assigned (assigned_to),
    KEY idx_leads_status (status),
    KEY idx_leads_status_lost_reason (status, lost_reason),
    KEY idx_leads_expected_close (expected_close_date),
    KEY idx_leads_tag (tag),
    KEY idx_leads_source (source),
    KEY idx_leads_category (lead_category),
    KEY idx_leads_ai_next_followup (ai_next_followup_at),
    KEY idx_leads_ai_followup_enabled (ai_followup_enabled),
    UNIQUE KEY uq_leads_source_external (tenant_id, source_system, external_id),
    KEY idx_leads_created_at (created_at),
    KEY idx_leads_report_period_status_category (created_at, status, lead_category),
    KEY idx_leads_report_owner_period (assigned_to, created_at, status),
    KEY idx_leads_report_owner_status_contact (assigned_to, status, last_contacted),
    KEY idx_leads_report_conversion_velocity (status, updated_at, created_at),
    CONSTRAINT fk_leads_assigned_to
        FOREIGN KEY (assigned_to) REFERENCES users(id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT chk_leads_category CHECK (lead_category IN ('course', 'internship', 'business', 'generic')),
    CONSTRAINT chk_leads_tag CHECK (tag IN ('new', 'hot', 'warm', 'cold')),
    CONSTRAINT chk_leads_deal_value CHECK (deal_value >= 0),
    CONSTRAINT chk_leads_probability CHECK (probability >= 0 AND probability <= 100),
    CONSTRAINT chk_leads_ai_score CHECK (ai_score IS NULL OR (ai_score >= 0 AND ai_score <= 100)),
    CONSTRAINT chk_leads_ai_followup_enabled CHECK (ai_followup_enabled IN (0, 1)),
    CONSTRAINT chk_leads_ai_engagement_score CHECK (ai_engagement_score BETWEEN 0 AND 100)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS ai_followup_history (
    id                INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id         INT UNSIGNED NOT NULL,
    lead_id           INT UNSIGNED NOT NULL,
    user_id           INT UNSIGNED NULL,
    channel           VARCHAR(40) NOT NULL DEFAULT 'WhatsApp',
    message_type      VARCHAR(80) NOT NULL DEFAULT 'follow_up',
    generated_message TEXT NULL,
    edited_message    TEXT NULL,
    final_message     TEXT NULL,
    sequence_step     INT NULL,
    temperature_snapshot VARCHAR(30) NULL,
    recipient_phone   VARCHAR(40) NULL,
    original_phone    VARCHAR(40) NULL,
    template_id       INT UNSIGNED NULL,
    template_text     TEXT NULL,
    status            VARCHAR(40) NOT NULL DEFAULT 'generated',
    delivery_status   VARCHAR(40) NOT NULL DEFAULT 'pending',
    skip_reason       TEXT NULL,
    outcome           VARCHAR(80) NULL,
    scheduled_for     DATETIME NULL,
    sent_at           DATETIME NULL,
    generated_at      DATETIME NULL,
    stopped_at        DATETIME NULL,
    stopped_reason    TEXT NULL,
    provider_message_id VARCHAR(190) NULL,
    provider_status   VARCHAR(40) NULL,
    provider_response LONGTEXT NULL,
    provider_error    TEXT NULL,
    automation_mode   VARCHAR(30) NOT NULL DEFAULT 'automatic',
    response_received_at DATETIME NULL,
    claimed_at        DATETIME NULL,
    idempotency_key   VARCHAR(190) NOT NULL,
    created_at        DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    KEY idx_ai_followup_history_tenant (tenant_id),
    CONSTRAINT fk_ai_followup_history_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    UNIQUE KEY uq_ai_followup_idempotency (idempotency_key),
    KEY idx_ai_followup_lead (lead_id),
    KEY idx_ai_followup_status (status),
    KEY idx_ai_followup_scheduled (scheduled_for),
    KEY idx_ai_followup_sequence (temperature_snapshot, sequence_step),
    KEY idx_ai_followup_recipient (recipient_phone),
    KEY idx_ai_followup_provider_message (provider_message_id),
    CONSTRAINT fk_ai_followup_lead
        FOREIGN KEY (lead_id) REFERENCES leads(id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_ai_followup_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT chk_ai_followup_status CHECK (status IN ('generated', 'pending', 'sent', 'delivered', 'read', 'failed', 'skipped', 'paused', 'manual', 'stopped', 'cancelled')),
    CONSTRAINT chk_ai_followup_delivery CHECK (delivery_status IN ('pending', 'accepted', 'sent', 'delivered', 'read', 'failed', 'skipped', 'stopped', 'cancelled'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS ai_followup_templates (
    id INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id INT UNSIGNED NOT NULL,
    temperature VARCHAR(30) NOT NULL,
    sequence_step INT NOT NULL,
    template_body TEXT NOT NULL,
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    description TEXT NULL,
    created_by INT UNSIGNED NULL,
    updated_by INT UNSIGNED NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_ai_followup_templates_tenant (tenant_id),
    CONSTRAINT fk_ai_followup_templates_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    UNIQUE KEY uq_ai_followup_template_step (tenant_id, temperature, sequence_step),
    KEY idx_ai_followup_template_active (temperature, is_active),
    CONSTRAINT fk_ai_template_created_by FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL,
    CONSTRAINT fk_ai_template_updated_by FOREIGN KEY (updated_by) REFERENCES users(id) ON DELETE SET NULL,
    CONSTRAINT chk_ai_template_temperature CHECK (temperature IN ('hot', 'warm')),
    CONSTRAINT chk_ai_template_step CHECK (sequence_step BETWEEN 1 AND 10)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS ai_followup_prompt_logs (
    id          INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id   INT UNSIGNED NOT NULL,
    followup_id INT UNSIGNED NULL,
    lead_id     INT UNSIGNED NOT NULL,
    model       VARCHAR(120) NULL,
    prompt      LONGTEXT NOT NULL,
    response    LONGTEXT NULL,
    status      VARCHAR(40) NOT NULL DEFAULT 'success',
    error       TEXT NULL,
    created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    KEY idx_ai_followup_prompt_logs_tenant (tenant_id),
    CONSTRAINT fk_ai_followup_prompt_logs_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    KEY idx_ai_prompt_followup (followup_id),
    KEY idx_ai_prompt_lead (lead_id),
    CONSTRAINT fk_ai_prompt_followup
        FOREIGN KEY (followup_id) REFERENCES ai_followup_history(id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT fk_ai_prompt_lead
        FOREIGN KEY (lead_id) REFERENCES leads(id)
        ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS customers (
    id           INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id    INT UNSIGNED NOT NULL,
    lead_id      INT UNSIGNED NOT NULL,
    name         VARCHAR(150) NOT NULL,
    phone        VARCHAR(40) NOT NULL,
    email        VARCHAR(190) NULL,
    company      VARCHAR(190) NULL,
    service      VARCHAR(190) NOT NULL,
    value        INT NOT NULL DEFAULT 0,
    status       VARCHAR(30) NOT NULL DEFAULT 'active',
    assigned_to  INT UNSIGNED NULL,
    last_contact DATE NULL,
    notes        TEXT NULL,
    rating       TINYINT UNSIGNED NULL,
    custom_fields_json LONGTEXT NULL,
    created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    KEY idx_customers_tenant (tenant_id),
    CONSTRAINT fk_customers_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    UNIQUE KEY uq_customers_lead_id (lead_id),
    KEY idx_customers_assigned (assigned_to),
    KEY idx_customers_status (status),
    KEY idx_customers_scope_status_contact (assigned_to, status, last_contact),
    KEY idx_customers_created_at (created_at),
    CONSTRAINT fk_customers_lead
        FOREIGN KEY (lead_id) REFERENCES leads(id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_customers_assigned_to
        FOREIGN KEY (assigned_to) REFERENCES users(id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT chk_customers_rating CHECK (rating IS NULL OR rating BETWEEN 1 AND 5),
    CONSTRAINT chk_customers_value CHECK (value >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS tasks (
    id           INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id    INT UNSIGNED NOT NULL,
    custom_fields_json LONGTEXT NULL,
    title        VARCHAR(255) NOT NULL,
    notes        TEXT NULL,
    related_type VARCHAR(50) NULL,
    related_id   INT UNSIGNED NULL,
    related_name VARCHAR(190) NULL,
    due_date     DATE NULL,
    reminder_at  DATETIME NULL,
    recurrence_rule VARCHAR(80) NULL,
    recurrence_parent_id INT UNSIGNED NULL,
    recurrence_next_due DATE NULL,
    reminder_sent_at DATETIME NULL,
    meeting_invite_sent_at DATETIME NULL,
    dependency_task_id INT UNSIGNED NULL,
    meeting_start DATETIME NULL,
    meeting_end DATETIME NULL,
    meeting_location VARCHAR(255) NULL,
    assigned_to  INT UNSIGNED NULL,
    priority     VARCHAR(30) NOT NULL DEFAULT 'Medium',
    status       VARCHAR(30) NOT NULL DEFAULT 'pending',
    completed_at DATETIME NULL,
    created_by   INT UNSIGNED NULL,
    created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    KEY idx_tasks_tenant (tenant_id),
    CONSTRAINT fk_tasks_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    KEY idx_tasks_assigned (assigned_to),
    KEY idx_tasks_status (status),
    KEY idx_tasks_due_date (due_date),
    KEY idx_tasks_scope_status_due (assigned_to, status, due_date),
    KEY idx_tasks_reminder (reminder_at),
    KEY idx_tasks_recurrence_parent (recurrence_parent_id),
    KEY idx_tasks_dependency (dependency_task_id),
    KEY idx_tasks_created_by (created_by),
    KEY idx_tasks_report_completed (status, completed_at, assigned_to),
    CONSTRAINT fk_tasks_recurrence_parent
        FOREIGN KEY (recurrence_parent_id) REFERENCES tasks(id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT fk_tasks_dependency
        FOREIGN KEY (dependency_task_id) REFERENCES tasks(id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT fk_tasks_assigned_to
        FOREIGN KEY (assigned_to) REFERENCES users(id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT fk_tasks_created_by
        FOREIGN KEY (created_by) REFERENCES users(id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT chk_tasks_priority CHECK (priority IN ('Low', 'Medium', 'High')),
    CONSTRAINT chk_tasks_status CHECK (status IN ('pending', 'done'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS meeting_invites (
    id              INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id       INT UNSIGNED NOT NULL,
    task_id         INT UNSIGNED NOT NULL,
    user_id         INT UNSIGNED NULL,
    recipient_name  VARCHAR(190) NULL,
    recipient_phone VARCHAR(40) NULL,
    recipient_email VARCHAR(190) NULL,
    channel         VARCHAR(40) NOT NULL DEFAULT 'WhatsApp',
    status          VARCHAR(30) NOT NULL DEFAULT 'sent',
    sent_at         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    KEY idx_meeting_invites_tenant (tenant_id),
    CONSTRAINT fk_meeting_invites_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    KEY idx_meeting_invites_task (task_id),
    KEY idx_meeting_invites_user (user_id),
    CONSTRAINT fk_meeting_invites_task
        FOREIGN KEY (task_id) REFERENCES tasks(id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_meeting_invites_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT chk_meeting_invites_status CHECK (status IN ('sent', 'failed', 'skipped'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS customer_notes (
    id          INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id   INT UNSIGNED NOT NULL,
    customer_id INT UNSIGNED NOT NULL,
    user_id     INT UNSIGNED NULL,
    note        TEXT NOT NULL,
    note_type   VARCHAR(40) NOT NULL DEFAULT 'general',
    created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    KEY idx_customer_notes_tenant (tenant_id),
    CONSTRAINT fk_customer_notes_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    KEY idx_customer_notes_customer (customer_id),
    KEY idx_customer_notes_user (user_id),
    CONSTRAINT fk_customer_notes_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_customer_notes_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT chk_customer_notes_type CHECK (note_type IN ('general', 'call', 'meeting', 'risk', 'success'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS customer_documents (
    id             INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id      INT UNSIGNED NOT NULL,
    customer_id    INT UNSIGNED NOT NULL,
    user_id        INT UNSIGNED NULL,
    file_name      VARCHAR(255) NOT NULL,
    mime_type      VARCHAR(120) NULL,
    file_size      INT NOT NULL DEFAULT 0,
    content_base64 LONGTEXT NULL,
    storage_key VARCHAR(64) NULL,
    description    TEXT NULL,
    created_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    UNIQUE KEY uq_customer_documents_storage_key (storage_key),
    KEY idx_customer_documents_tenant (tenant_id),
    CONSTRAINT fk_customer_documents_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    KEY idx_customer_documents_customer (customer_id),
    KEY idx_customer_documents_user (user_id),
    CONSTRAINT fk_customer_documents_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_customer_documents_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT chk_customer_documents_size CHECK (file_size >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS saved_views (
    id         INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id  INT UNSIGNED NOT NULL,
    user_id    INT UNSIGNED NOT NULL,
    module     VARCHAR(80) NOT NULL,
    name       VARCHAR(150) NOT NULL,
    filters    JSON NOT NULL,
    is_default TINYINT(1) NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    KEY idx_saved_views_tenant (tenant_id),
    CONSTRAINT fk_saved_views_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    KEY idx_saved_views_user_module (user_id, module),
    CONSTRAINT fk_saved_views_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT chk_saved_views_default CHECK (is_default IN (0, 1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS support_tickets (
    id               INT UNSIGNED NOT NULL AUTO_INCREMENT,
    subject          VARCHAR(255) NOT NULL,
    description      TEXT NULL,
    customer_id      INT UNSIGNED NULL,
    customer_name    VARCHAR(190) NULL,
    priority         VARCHAR(30) NOT NULL DEFAULT 'Medium',
    status           VARCHAR(30) NOT NULL DEFAULT 'open',
    sla_due_at       DATETIME NULL,
    assigned_to      INT UNSIGNED NULL,
    created_by       INT UNSIGNED NULL,
    resolved_at      DATETIME NULL,
    resolution_notes TEXT NULL,
    created_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    KEY idx_support_status (status),
    KEY idx_support_priority (priority),
    KEY idx_support_assigned (assigned_to),
    KEY idx_support_customer (customer_id),
    KEY idx_support_sla (sla_due_at),
    CONSTRAINT fk_support_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT fk_support_assigned
        FOREIGN KEY (assigned_to) REFERENCES users(id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT fk_support_created_by
        FOREIGN KEY (created_by) REFERENCES users(id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT chk_support_priority CHECK (priority IN ('Low', 'Medium', 'High')),
    CONSTRAINT chk_support_status CHECK (status IN ('open', 'in_progress', 'resolved', 'closed'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS ticket_history (
    id         INT UNSIGNED NOT NULL AUTO_INCREMENT,
    ticket_id  INT UNSIGNED NOT NULL,
    user_id    INT UNSIGNED NULL,
    action     VARCHAR(80) NOT NULL,
    note       TEXT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    KEY idx_ticket_history_ticket (ticket_id),
    CONSTRAINT fk_ticket_history_ticket
        FOREIGN KEY (ticket_id) REFERENCES support_tickets(id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_ticket_history_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS courses (
    id          INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id   INT UNSIGNED NOT NULL,
    name        VARCHAR(190) NOT NULL,
    category    VARCHAR(40) NOT NULL DEFAULT 'course',
    duration    VARCHAR(80) NULL,
    fee         INT NOT NULL DEFAULT 0,
    status      VARCHAR(30) NOT NULL DEFAULT 'active',
    description TEXT NULL,
    created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    KEY idx_courses_tenant (tenant_id),
    CONSTRAINT fk_courses_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    KEY idx_courses_status (status),
    CONSTRAINT chk_courses_category CHECK (category IN ('course', 'internship')),
    CONSTRAINT chk_courses_status CHECK (status IN ('active', 'inactive')),
    CONSTRAINT chk_courses_fee CHECK (fee >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS batches (
    id         INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id  INT UNSIGNED NOT NULL,
    course_id  INT UNSIGNED NULL,
    name       VARCHAR(190) NOT NULL,
    mentor_id  INT UNSIGNED NULL,
    start_date DATE NULL,
    end_date   DATE NULL,
    schedule   VARCHAR(190) NULL,
    capacity   INT NOT NULL DEFAULT 0,
    status     VARCHAR(30) NOT NULL DEFAULT 'planned',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    KEY idx_batches_tenant (tenant_id),
    CONSTRAINT fk_batches_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    KEY idx_batches_course (course_id),
    KEY idx_batches_mentor (mentor_id),
    KEY idx_batches_status (status),
    CONSTRAINT fk_batches_course
        FOREIGN KEY (course_id) REFERENCES courses(id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT fk_batches_mentor
        FOREIGN KEY (mentor_id) REFERENCES users(id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT chk_batches_status CHECK (status IN ('planned', 'running', 'completed', 'cancelled')),
    CONSTRAINT chk_batches_capacity CHECK (capacity >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS students (
    id                 INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id          INT UNSIGNED NOT NULL,
    name               VARCHAR(150) NOT NULL,
    phone              VARCHAR(40) NOT NULL,
    email              VARCHAR(190) NULL,
    course_id          INT UNSIGNED NULL,
    batch_id           INT UNSIGNED NULL,
    lead_id            INT UNSIGNED NULL,
    status             VARCHAR(30) NOT NULL DEFAULT 'enrolled',
    attendance_percent TINYINT UNSIGNED NOT NULL DEFAULT 0,
    placement_status   VARCHAR(40) NOT NULL DEFAULT 'not_started',
    notes              TEXT NULL,
    created_at         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    KEY idx_students_tenant (tenant_id),
    CONSTRAINT fk_students_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    KEY idx_students_course (course_id),
    KEY idx_students_batch (batch_id),
    KEY idx_students_status (status),
    CONSTRAINT fk_students_course
        FOREIGN KEY (course_id) REFERENCES courses(id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT fk_students_batch
        FOREIGN KEY (batch_id) REFERENCES batches(id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT fk_students_lead
        FOREIGN KEY (lead_id) REFERENCES leads(id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT chk_students_status CHECK (status IN ('enrolled', 'active', 'completed', 'dropped')),
    CONSTRAINT chk_students_attendance CHECK (attendance_percent BETWEEN 0 AND 100)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS ai_interactions (
    id         INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id  INT UNSIGNED NOT NULL,
    user_id    INT UNSIGNED NULL,
    conversation_id VARCHAR(64) NULL,
    conversation_title VARCHAR(160) NULL,
    is_pinned TINYINT(1) NOT NULL DEFAULT 0,
    prompt     TEXT NOT NULL,
    response   TEXT NOT NULL,
    intent     VARCHAR(80) NOT NULL DEFAULT 'copilot',
    model      VARCHAR(100) NULL,
    status     VARCHAR(30) NOT NULL DEFAULT 'success',
    sources    VARCHAR(255) NULL,
    response_format VARCHAR(30) NOT NULL DEFAULT 'summary',
    response_data JSON NULL,
    row_count INT UNSIGNED NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    KEY idx_ai_interactions_tenant (tenant_id),
    CONSTRAINT fk_ai_interactions_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    KEY idx_ai_interactions_user (user_id),
    KEY idx_ai_interactions_user_created (user_id, created_at),
    KEY idx_ai_interactions_conversation (user_id, conversation_id, created_at),
    CONSTRAINT fk_ai_interactions_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS ai_action_logs (
    id             INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id      INT UNSIGNED NOT NULL,
    conversation_id VARCHAR(64) NULL,
    interaction_id INT UNSIGNED NULL,
    requested_by   INT UNSIGNED NULL,
    tool           VARCHAR(40) NOT NULL,
    target_type    VARCHAR(20) NOT NULL,
    target_id      INT UNSIGNED NULL,
    payload        TEXT NOT NULL,
    summary        TEXT NULL,
    original_instruction TEXT NULL,
    requester_role VARCHAR(40) NULL,
    status         VARCHAR(20) NOT NULL DEFAULT 'proposed',
    status_reason  TEXT NULL,
    result_summary TEXT NULL,
    risk_level     VARCHAR(20) NOT NULL DEFAULT 'medium',
    permission_page VARCHAR(40) NULL,
    permission_action VARCHAR(40) NULL,
    idempotency_key VARCHAR(80) NULL,
    confirmed_by  INT UNSIGNED NULL,
    confirmed_at  DATETIME NULL,
    cancelled_at  DATETIME NULL,
    failed_at     DATETIME NULL,
    expires_at    DATETIME NULL,
    before_snapshot JSON NULL,
    after_snapshot JSON NULL,
    created_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    executed_at    DATETIME NULL,

    PRIMARY KEY (id),
    KEY idx_ai_action_logs_tenant (tenant_id),
    CONSTRAINT fk_ai_action_logs_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    KEY idx_ai_action_logs_conversation (conversation_id),
    UNIQUE KEY uq_ai_action_logs_idempotency (tenant_id, requested_by, idempotency_key),
    CONSTRAINT fk_ai_action_logs_interaction
        FOREIGN KEY (interaction_id) REFERENCES ai_interactions(id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT fk_ai_action_logs_requested_by
        FOREIGN KEY (requested_by) REFERENCES users(id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT fk_ai_action_logs_confirmed_by
        FOREIGN KEY (confirmed_by) REFERENCES users(id)
        ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS workflow_rules (
    id             INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id      INT UNSIGNED NOT NULL,
    name           VARCHAR(190) NOT NULL,
    description    TEXT NULL,
    entity_type    VARCHAR(40) NOT NULL DEFAULT 'lead',
    trigger_type   VARCHAR(80) NOT NULL DEFAULT 'status_changed',
    trigger_config JSON NULL,
    conditions     JSON NULL,
    actions        JSON NOT NULL,
    is_active      TINYINT(1) NOT NULL DEFAULT 1,
    created_by     INT UNSIGNED NULL,
    created_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    KEY idx_workflow_rules_tenant (tenant_id),
    CONSTRAINT fk_workflow_rules_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    KEY idx_workflow_rules_active (is_active, entity_type, trigger_type),
    KEY idx_workflow_rules_created_by (created_by),
    CONSTRAINT fk_workflow_rules_created_by
        FOREIGN KEY (created_by) REFERENCES users(id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT chk_workflow_rules_entity CHECK (entity_type IN ('lead', 'task')),
    CONSTRAINT chk_workflow_rules_trigger CHECK (trigger_type IN ('status_changed')),
    CONSTRAINT chk_workflow_rules_active CHECK (is_active IN (0, 1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS workflow_rule_runs (
    id          INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id   INT UNSIGNED NOT NULL,
    rule_id     INT UNSIGNED NOT NULL,
    entity_type VARCHAR(40) NOT NULL,
    entity_id   INT UNSIGNED NOT NULL,
    status      VARCHAR(30) NOT NULL DEFAULT 'success',
    detail      TEXT NULL,
    created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    KEY idx_workflow_rule_runs_tenant (tenant_id),
    CONSTRAINT fk_workflow_rule_runs_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    KEY idx_workflow_runs_rule (rule_id),
    KEY idx_workflow_runs_entity (entity_type, entity_id),
    KEY idx_workflow_runs_status (status),
    KEY idx_workflow_runs_created_at (created_at),
    CONSTRAINT fk_workflow_runs_rule
        FOREIGN KEY (rule_id) REFERENCES workflow_rules(id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT chk_workflow_runs_status CHECK (status IN ('success', 'skipped', 'error'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS campaigns (
    id            INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id     INT UNSIGNED NOT NULL,
    agency_id     INT NULL,
    name          VARCHAR(190) NOT NULL,
    channel       VARCHAR(40) NOT NULL DEFAULT 'WhatsApp',
    audience      VARCHAR(190) NOT NULL DEFAULT 'All leads',
    message_body  TEXT NOT NULL,
    from_name     VARCHAR(190) NOT NULL DEFAULT 'Digidara Technologies',
    template_name VARCHAR(190) NULL,
    template_language VARCHAR(40) NULL,
    template_category VARCHAR(40) NULL,
    template_snapshot JSON NULL,
    variable_mapping JSON NULL,
    header_type VARCHAR(40) NULL,
    media_id VARCHAR(190) NULL,
    media_filename VARCHAR(255) NULL,
    audience_type VARCHAR(40) NOT NULL DEFAULT 'all',
    audience_filter JSON NULL,
    audience_snapshot JSON NULL,
    status        VARCHAR(30) NOT NULL DEFAULT 'draft',
    scheduled_at  DATETIME NULL,
    started_at DATETIME NULL,
    completed_at DATETIME NULL,
    paused_at DATETIME NULL,
    cancelled_at DATETIME NULL,
    sent_at       DATETIME NULL,
    total_count INT NOT NULL DEFAULT 0,
    eligible_count INT NOT NULL DEFAULT 0,
    queued_count INT NOT NULL DEFAULT 0,
    sent_count    INT NOT NULL DEFAULT 0,
    delivered_count INT NOT NULL DEFAULT 0,
    read_count INT NOT NULL DEFAULT 0,
    replied_count INT NOT NULL DEFAULT 0,
    failed_count INT NOT NULL DEFAULT 0,
    skipped_count INT NOT NULL DEFAULT 0,
    opted_out_count INT NOT NULL DEFAULT 0,
    opened_count  INT NOT NULL DEFAULT 0,
    reply_count   INT NOT NULL DEFAULT 0,
    created_by    INT UNSIGNED NULL,
    created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    KEY idx_campaigns_tenant (tenant_id),
    CONSTRAINT fk_campaigns_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    KEY idx_campaigns_status (status),
    KEY idx_campaigns_agency (agency_id),
    KEY idx_campaigns_channel (channel),
    KEY idx_campaigns_created_by (created_by),
    KEY idx_campaigns_created_at (created_at),
    CONSTRAINT fk_campaigns_created_by
        FOREIGN KEY (created_by) REFERENCES users(id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT chk_campaigns_status CHECK (status IN ('draft', 'validated', 'scheduled', 'queued', 'sending', 'paused', 'completed', 'cancelled', 'failed', 'sent')),
    CONSTRAINT chk_campaigns_counts CHECK (sent_count >= 0 AND opened_count >= 0 AND reply_count >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS campaign_recipients (
    id INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id INT UNSIGNED NOT NULL,
    agency_id INT NULL,
    campaign_id INT UNSIGNED NOT NULL,
    lead_id INT UNSIGNED NULL,
    customer_id INT UNSIGNED NULL,
    recipient_name VARCHAR(190) NULL,
    recipient_phone VARCHAR(40) NULL,
    normalized_phone VARCHAR(32) NOT NULL,
    rendered_variables JSON NULL,
    provider_message_id VARCHAR(190) NULL,
    provider_response LONGTEXT NULL,
    status VARCHAR(40) NOT NULL DEFAULT 'queued',
    skip_reason TEXT NULL,
    error_code VARCHAR(80) NULL,
    error_message TEXT NULL,
    queued_at DATETIME NULL,
    sending_at DATETIME NULL,
    accepted_at DATETIME NULL,
    sent_at DATETIME NULL,
    delivered_at DATETIME NULL,
    read_at DATETIME NULL,
    replied_at DATETIME NULL,
    last_event_at DATETIME NULL,
    reply_count INT NOT NULL DEFAULT 0,
    last_reply_text TEXT NULL,
    last_reply_at DATETIME NULL,
    retry_count INT NOT NULL DEFAULT 0,
    next_retry_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_campaign_recipients_tenant (tenant_id),
    CONSTRAINT fk_campaign_recipients_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    UNIQUE KEY uq_campaign_recipient_phone (campaign_id, normalized_phone),
    UNIQUE KEY uq_campaign_recipient_provider (provider_message_id),
    KEY idx_campaign_recipients_agency (agency_id),
    KEY idx_campaign_recipients_campaign (campaign_id),
    KEY idx_campaign_recipients_lead (lead_id),
    KEY idx_campaign_recipients_status (status),
    KEY idx_campaign_recipients_provider (provider_message_id),
    CONSTRAINT fk_campaign_recipients_campaign FOREIGN KEY (campaign_id) REFERENCES campaigns(id) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_campaign_recipients_lead FOREIGN KEY (lead_id) REFERENCES leads(id) ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT fk_campaign_recipients_customer FOREIGN KEY (customer_id) REFERENCES customers(id) ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS whatsapp_templates (
    id INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id INT UNSIGNED NOT NULL,
    agency_id INT NULL,
    meta_template_id VARCHAR(190) NOT NULL,
    name VARCHAR(190) NOT NULL,
    language VARCHAR(40) NOT NULL,
    category VARCHAR(40) NULL,
    status VARCHAR(40) NOT NULL,
    components JSON NOT NULL,
    header_type VARCHAR(40) NULL,
    body_text TEXT NULL,
    footer_text TEXT NULL,
    buttons JSON NULL,
    source VARCHAR(40) NOT NULL DEFAULT 'meta',
    blueprint_key VARCHAR(100) NULL,
    waba_id VARCHAR(190) NULL,
    rejection_reason TEXT NULL,
    sample_values JSON NULL,
    sample_media_handle TEXT NULL,
    sample_media_filename VARCHAR(255) NULL,
    is_campaign_eligible TINYINT(1) NOT NULL DEFAULT 1,
    submitted_at DATETIME NULL,
    created_by INT UNSIGNED NULL,
    last_synced_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_whatsapp_templates_tenant (tenant_id),
    CONSTRAINT fk_whatsapp_templates_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    UNIQUE KEY uq_whatsapp_template_agency_meta (agency_id, meta_template_id),
    KEY idx_whatsapp_templates_agency (agency_id),
    KEY idx_whatsapp_templates_name (name),
    KEY idx_whatsapp_templates_status (status),
    KEY idx_whatsapp_templates_blueprint (blueprint_key),
    KEY idx_whatsapp_templates_waba (waba_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS whatsapp_template_triggers (
    id INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id INT UNSIGNED NOT NULL,
    event_key VARCHAR(80) NOT NULL,
    enabled TINYINT(1) NOT NULL DEFAULT 0,
    template_id INT UNSIGNED NULL,
    variable_mapping JSON NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_whatsapp_trigger_tenant_event (tenant_id, event_key),
    KEY idx_whatsapp_trigger_tenant (tenant_id),
    KEY idx_whatsapp_trigger_template (template_id),
    CONSTRAINT fk_whatsapp_trigger_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_whatsapp_trigger_template FOREIGN KEY (template_id) REFERENCES whatsapp_templates(id) ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS whatsapp_template_audit_events (
    id INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id INT UNSIGNED NOT NULL,
    template_id INT UNSIGNED NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    from_status VARCHAR(40) NULL,
    to_status VARCHAR(40) NULL,
    detail JSON NULL,
    created_by INT UNSIGNED NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_whatsapp_template_audit_tenant (tenant_id),
    KEY idx_whatsapp_template_audit_template (template_id),
    CONSTRAINT fk_whatsapp_template_audit_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_whatsapp_template_audit_template FOREIGN KEY (template_id) REFERENCES whatsapp_templates(id) ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS whatsapp_template_media (
    id INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id INT UNSIGNED NOT NULL,
    template_id INT UNSIGNED NULL,
    filename VARCHAR(255) NOT NULL,
    mime_type VARCHAR(100) NOT NULL,
    meta_handle TEXT NOT NULL,
    purpose VARCHAR(40) NOT NULL DEFAULT 'review_sample',
    created_by INT UNSIGNED NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_whatsapp_template_media_tenant (tenant_id),
    KEY idx_whatsapp_template_media_template (template_id),
    CONSTRAINT fk_whatsapp_template_media_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_whatsapp_template_media_template FOREIGN KEY (template_id) REFERENCES whatsapp_templates(id) ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS message_events (
    id INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id INT UNSIGNED NOT NULL,
    agency_id INT NULL,
    provider_message_id VARCHAR(190) NULL,
    campaign_recipient_id INT UNSIGNED NULL,
    event_type VARCHAR(40) NOT NULL,
    event_timestamp DATETIME NULL,
    raw_event JSON NULL,
    event_hash CHAR(64) NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_message_events_tenant (tenant_id),
    CONSTRAINT fk_message_events_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    UNIQUE KEY uq_message_events_hash (event_hash),
    KEY idx_message_events_agency (agency_id),
    KEY idx_message_events_provider (provider_message_id),
    KEY idx_message_events_recipient (campaign_recipient_id),
    KEY idx_message_events_type (event_type),
    CONSTRAINT fk_message_events_recipient FOREIGN KEY (campaign_recipient_id) REFERENCES campaign_recipients(id) ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS message_logs (
    id             INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id      INT UNSIGNED NOT NULL,
    campaign_id    INT UNSIGNED NULL,
    recipient_type VARCHAR(50) NULL,
    recipient_id   INT UNSIGNED NULL,
    recipient_name VARCHAR(190) NULL,
    channel        VARCHAR(40) NULL,
    message_body   TEXT NULL,
    status         VARCHAR(30) NOT NULL DEFAULT 'sent',
    template_used  VARCHAR(190) NULL,
    recipient_phone VARCHAR(40) NULL,
    provider_message_id VARCHAR(190) NULL,
    provider_status VARCHAR(40) NULL,
    provider_response LONGTEXT NULL,
    error_message TEXT NULL,
    followup_id INT UNSIGNED NULL,
    sent_at        DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    KEY idx_message_logs_tenant (tenant_id),
    CONSTRAINT fk_message_logs_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    KEY idx_message_logs_campaign (campaign_id),
    KEY idx_message_logs_recipient (recipient_type, recipient_id),
    KEY idx_message_logs_recipient_sent (recipient_type, recipient_id, sent_at),
    KEY idx_message_logs_status (status),
    KEY idx_message_logs_template (template_used),
    KEY idx_message_logs_followup (followup_id),
    KEY idx_message_logs_sent_at (sent_at),
    CONSTRAINT fk_message_logs_campaign
        FOREIGN KEY (campaign_id) REFERENCES campaigns(id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT chk_message_logs_status CHECK (status IN ('sent', 'failed', 'skipped'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS communication_summaries (
    id             INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id      INT UNSIGNED NOT NULL,
    recipient_type VARCHAR(50) NOT NULL,
    recipient_id   INT UNSIGNED NOT NULL,
    recipient_name VARCHAR(190) NULL,
    channel        VARCHAR(40) NOT NULL DEFAULT 'Mixed',
    summary_text   TEXT NOT NULL,
    key_points     TEXT NULL,
    sentiment      VARCHAR(40) NOT NULL DEFAULT 'neutral',
    next_action    TEXT NULL,
    message_count  INT NOT NULL DEFAULT 0,
    model          VARCHAR(120) NULL,
    created_by     INT UNSIGNED NULL,
    created_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    KEY idx_comm_summaries_tenant (tenant_id),
    CONSTRAINT fk_communication_summaries_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    KEY idx_comm_summaries_recipient (recipient_type, recipient_id),
    KEY idx_comm_summaries_channel (channel),
    KEY idx_comm_summaries_created_by (created_by),
    KEY idx_comm_summaries_created_at (created_at),
    CONSTRAINT fk_comm_summaries_created_by
        FOREIGN KEY (created_by) REFERENCES users(id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT chk_comm_summaries_message_count CHECK (message_count >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS activity_log (
    id          INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id   INT UNSIGNED NOT NULL,
    user_id     INT UNSIGNED NULL,
    action      VARCHAR(120) NOT NULL,
    entity_type VARCHAR(80) NULL,
    entity_id   INT UNSIGNED NULL,
    entity_name VARCHAR(190) NULL,
    meta        TEXT NULL,
    created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    KEY idx_activity_log_tenant (tenant_id),
    CONSTRAINT fk_activity_log_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    KEY idx_activity_user (user_id),
    KEY idx_activity_entity (entity_type, entity_id),
    KEY idx_activity_created_at (created_at),
    CONSTRAINT fk_activity_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS notifications (
    id         INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id  INT UNSIGNED NOT NULL,
    user_id    INT UNSIGNED NULL,
    type       VARCHAR(80) NULL,
    title      VARCHAR(190) NOT NULL,
    body       TEXT NULL,
    is_read    TINYINT(1) NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    KEY idx_notifications_tenant (tenant_id),
    CONSTRAINT fk_notifications_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    KEY idx_notifications_user (user_id, is_read),
    KEY idx_notifications_user_read_created (user_id, is_read, created_at),
    KEY idx_notifications_created_at (created_at),
    KEY idx_notifications_type (type),
    CONSTRAINT fk_notifications_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT chk_notifications_is_read CHECK (is_read IN (0, 1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS company_settings (
    id                         INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id                  INT UNSIGNED NOT NULL,
    company_name               VARCHAR(190) NOT NULL DEFAULT 'Digidara Technologies Pvt Ltd',
    tagline                    VARCHAR(255) NULL,
    about_crm                  TEXT NULL,
    website                    VARCHAR(255) NOT NULL DEFAULT 'https://digidaratechnologies.com',
    email                      VARCHAR(190) NOT NULL DEFAULT 'info@digidaratechnologies.com',
    phone                      VARCHAR(40) NULL,
    city                       VARCHAR(190) NOT NULL DEFAULT 'Coimbatore, Tamil Nadu, India',
    gst_number                 VARCHAR(40) NULL,
    logo_url                   MEDIUMTEXT NULL,
    primary_color              VARCHAR(20) NOT NULL DEFAULT '#534AB7',
    google_review_url          VARCHAR(500) NOT NULL DEFAULT 'https://g.page/r/CXarerFSXX1qEBM/review',
    google_review_place_id     VARCHAR(255) NULL,
    google_review_api_key      VARCHAR(255) NULL,
    whatsapp_api_token         TEXT NULL,
    whatsapp_phone_number_id   VARCHAR(100) NULL,
    gmail_address              VARCHAR(190) NULL,
    gmail_app_password         VARCHAR(255) NULL,
    course_name_options        TEXT NULL,
    internship_name_options    TEXT NULL,
    business_service_options   TEXT NULL,
    employee_branch_options    TEXT NULL,
    employee_department_options TEXT NULL,
    lead_customization_json    LONGTEXT NULL,
    ai_followups_enabled       TINYINT(1) NOT NULL DEFAULT 0,
    ai_followup_hot_interval_days INT NOT NULL DEFAULT 2,
    ai_followup_warm_interval_days INT NOT NULL DEFAULT 4,
    ai_followup_cold_interval_days INT NOT NULL DEFAULT 5,
    ai_followup_business_hours VARCHAR(40) NOT NULL DEFAULT '09:00-18:00',
    ai_followup_working_days   VARCHAR(80) NOT NULL DEFAULT 'Mon,Tue,Wed,Thu,Fri,Sat',
    ai_followup_max_count      INT NOT NULL DEFAULT 10,
    ai_followup_stop_after_no_response INT NOT NULL DEFAULT 0,
    ai_followup_preferred_channel VARCHAR(40) NOT NULL DEFAULT 'WhatsApp',
    ai_followup_llm_model      VARCHAR(120) NOT NULL DEFAULT 'llama3-8b-8192',
    updated_at                 DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    UNIQUE KEY uq_company_settings_tenant (tenant_id),
    CONSTRAINT fk_company_settings_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_company_ai_followups_enabled CHECK (ai_followups_enabled IN (0, 1)),
    CONSTRAINT chk_company_ai_followup_max CHECK (ai_followup_max_count >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS integrations (
    id         INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id  INT UNSIGNED NOT NULL,
    name       VARCHAR(100) NOT NULL,
    type       VARCHAR(40) NOT NULL,
    is_active  TINYINT(1) NOT NULL DEFAULT 1,
    config     JSON NOT NULL,
    agency_id  INT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    KEY idx_integrations_tenant (tenant_id),
    CONSTRAINT fk_integrations_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT,
    UNIQUE KEY uq_integrations_tenant_agency_type (tenant_id, agency_id, type),
    KEY idx_integrations_type_active (type, is_active),
    KEY idx_integrations_agency (agency_id),
    CONSTRAINT chk_integrations_active CHECK (is_active IN (0, 1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Maps a voice-ai/web-chatbot tenant id to the CRM tenant its synced leads
-- belong to (those products are themselves multi-tenant; CRM's shared
-- /api/integrations/leads endpoint needs to know which CRM tenant a given
-- incoming payload's tenant_id refers to). Unmapped source tenants fall
-- back to the legacy CRM tenant -- see routes/integrations.py::resolve_crm_tenant.
CREATE TABLE IF NOT EXISTS tenant_sync_sources (
    id               INT UNSIGNED NOT NULL AUTO_INCREMENT,
    crm_tenant_id    INT UNSIGNED NOT NULL,
    source_system    VARCHAR(40) NOT NULL,
    source_tenant_id VARCHAR(190) NOT NULL,
    source_tenant_name VARCHAR(190) NULL,
    created_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    UNIQUE KEY uq_tenant_sync_source (source_system, source_tenant_id),
    UNIQUE KEY uq_crm_tenant_sync_source (crm_tenant_id, source_system),
    KEY idx_tenant_sync_sources_crm_tenant (crm_tenant_id),
    CONSTRAINT fk_tenant_sync_sources_tenant FOREIGN KEY (crm_tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS crm_plans (
    id               INT UNSIGNED NOT NULL AUTO_INCREMENT,
    code             VARCHAR(40) NOT NULL,
    name             VARCHAR(80) NOT NULL,
    price_paise      INT NOT NULL,
    monthly_price_paise INT NULL,
    annual_price_paise INT NULL,
    catalogue_version VARCHAR(30) NOT NULL DEFAULT 'legacy_v1',
    sort_order INT NOT NULL DEFAULT 0,
    razorpay_plan_id VARCHAR(64) NULL,
    is_active        TINYINT(1) NOT NULL DEFAULT 1,
    created_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    UNIQUE KEY uq_crm_plans_code (code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS crm_features (
    id         INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `key`      VARCHAR(100) NOT NULL,
    name       VARCHAR(120) NOT NULL,
    area       VARCHAR(50) NOT NULL,
    is_active  TINYINT(1) NOT NULL DEFAULT 1,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_crm_features_key (`key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS crm_plan_features (
    id          INT UNSIGNED NOT NULL AUTO_INCREMENT,
    plan_code   VARCHAR(40) NOT NULL,
    feature_key VARCHAR(100) NOT NULL,
    included    TINYINT(1) NOT NULL DEFAULT 1,
    created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_crm_plan_feature (plan_code, feature_key),
    KEY idx_crm_plan_features_plan (plan_code, included),
    CONSTRAINT fk_crm_plan_features_plan FOREIGN KEY (plan_code) REFERENCES crm_plans(code) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_crm_plan_features_feature FOREIGN KEY (feature_key) REFERENCES crm_features(`key`) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS crm_plan_limits (
    id           INT UNSIGNED NOT NULL AUTO_INCREMENT,
    plan_code    VARCHAR(40) NOT NULL,
    resource_key VARCHAR(80) NOT NULL,
    limit_value  BIGINT NOT NULL,
    created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_crm_plan_limit (plan_code, resource_key),
    CONSTRAINT fk_crm_plan_limits_plan FOREIGN KEY (plan_code) REFERENCES crm_plans(code) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS crm_subscriptions (
    id                       INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id                INT UNSIGNED NOT NULL,
    plan_code                VARCHAR(40) NOT NULL,
    razorpay_subscription_id VARCHAR(64) NULL,
    razorpay_customer_id     VARCHAR(64) NULL,
    status                   VARCHAR(30) NOT NULL DEFAULT 'created',
    current_period_end       DATETIME NULL,
    extra_user_count         INT NOT NULL DEFAULT 0,
    razorpay_plan_id         VARCHAR(64) NULL,
    cycle                    VARCHAR(20) NOT NULL DEFAULT 'monthly',
    payment_method           VARCHAR(20) NULL,
    amount_paise             INT NULL,
    current_start            DATETIME NULL,
    start_at                 DATETIME NULL,
    cancel_at_cycle_end      TINYINT(1) NOT NULL DEFAULT 0,
    replaces_subscription_id VARCHAR(64) NULL,
    pending_since            DATETIME NULL,
    is_legacy                TINYINT(1) NOT NULL DEFAULT 0,
    scheduled_plan_code      VARCHAR(40) NULL,
    scheduled_change_at      DATETIME NULL,
    last_payment_error       VARCHAR(255) NULL,
    last_payment_failed_at   DATETIME NULL,
    created_at               DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at               DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    UNIQUE KEY uq_crm_subscriptions_rzp (razorpay_subscription_id),
    KEY idx_crm_subscriptions_tenant (tenant_id),
    KEY idx_crm_subscriptions_tenant_status (tenant_id, status),
    CONSTRAINT fk_crm_subscriptions_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS crm_plan_variants (
    id               INT UNSIGNED NOT NULL AUTO_INCREMENT,
    plan_code        VARCHAR(40) NOT NULL,
    extra_user_count INT NOT NULL,
    price_paise      INT NOT NULL,
    razorpay_plan_id VARCHAR(64) NOT NULL,
    created_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_crm_plan_variant (plan_code, extra_user_count, price_paise),
    UNIQUE KEY uq_crm_plan_variant_rzp (razorpay_plan_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS crm_payment_events (
    id         INT UNSIGNED NOT NULL AUTO_INCREMENT,
    event_id   VARCHAR(80) NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    payload    LONGTEXT NULL,
    processed_at DATETIME NULL,
    error      VARCHAR(255) NULL,

    PRIMARY KEY (id),
    UNIQUE KEY uq_crm_payment_events (event_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS crm_billing_payments (
    id                       INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id                INT UNSIGNED NOT NULL,
    razorpay_subscription_id VARCHAR(64) NULL,
    razorpay_payment_id      VARCHAR(80) NOT NULL,
    razorpay_invoice_id      VARCHAR(80) NULL,
    amount_paise             INT NOT NULL,
    plan_code                VARCHAR(40) NULL,
    period_start             DATETIME NULL,
    period_end               DATETIME NULL,
    invoice_url              VARCHAR(500) NULL,
    paid_at                  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_at               DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    UNIQUE KEY uq_crm_billing_payments_payment (razorpay_payment_id),
    KEY idx_crm_billing_payments_tenant (tenant_id, paid_at),
    KEY idx_crm_billing_payments_invoice (razorpay_invoice_id),
    CONSTRAINT fk_crm_billing_payments_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS crm_payment_page_intents (
    id                  INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id           INT UNSIGNED NOT NULL,
    user_id             INT UNSIGNED NULL,
    email               VARCHAR(190) NOT NULL,
    plan_code           VARCHAR(40) NOT NULL,
    extra_user_count    INT NOT NULL DEFAULT 0,
    status              VARCHAR(30) NOT NULL DEFAULT 'pending',
    razorpay_payment_id VARCHAR(80) NULL,
    amount_paise        INT NULL,
    created_at          DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    paid_at             DATETIME NULL,

    PRIMARY KEY (id),
    UNIQUE KEY uq_crm_payment_page_intents_payment (razorpay_payment_id),
    KEY idx_crm_payment_page_intent_email (email, status, created_at),
    KEY idx_crm_payment_page_intent_tenant (tenant_id, created_at),
    KEY idx_crm_payment_page_intent_user (user_id),
    CONSTRAINT fk_crm_payment_page_intents_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_crm_payment_page_intents_user FOREIGN KEY (user_id) REFERENCES users(id) ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS crm_usage_events (
    id                    INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id             INT UNSIGNED NOT NULL,
    service               VARCHAR(30) NOT NULL,
    usage_type            VARCHAR(50) NOT NULL,
    units                 DECIMAL(12,4) NOT NULL DEFAULT 1,
    provider_cost_paise   INT NOT NULL DEFAULT 0,
    customer_charge_paise INT NOT NULL DEFAULT 0,
    external_id           VARCHAR(190) NULL,
    metadata_json         LONGTEXT NULL,
    occurred_at           DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_at            DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_crm_usage_external (tenant_id, service, external_id),
    KEY idx_crm_usage_tenant_date (tenant_id, occurred_at),
    CONSTRAINT fk_crm_usage_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS crm_tenant_usage (
    id                INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id         INT UNSIGNED NOT NULL,
    resource_key      VARCHAR(80) NOT NULL,
    period_start      DATETIME NOT NULL,
    period_end        DATETIME NOT NULL,
    used_quantity     BIGINT NOT NULL DEFAULT 0,
    reserved_quantity BIGINT NOT NULL DEFAULT 0,
    updated_at        DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_crm_tenant_usage_period (tenant_id, resource_key, period_start),
    KEY idx_crm_tenant_usage_lookup (tenant_id, resource_key, period_end),
    CONSTRAINT fk_crm_tenant_usage_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS crm_usage_transactions (
    id              INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id       INT UNSIGNED NOT NULL,
    resource_key    VARCHAR(80) NOT NULL,
    operation       VARCHAR(80) NOT NULL,
    idempotency_key VARCHAR(190) NOT NULL,
    quantity        BIGINT NOT NULL,
    status          VARCHAR(20) NOT NULL DEFAULT 'reserved',
    period_start    DATETIME NOT NULL,
    period_end      DATETIME NOT NULL,
    metadata_json   LONGTEXT NULL,
    created_by      INT UNSIGNED NULL,
    created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_crm_usage_transaction_key (tenant_id, resource_key, idempotency_key),
    KEY idx_crm_usage_transactions_period (tenant_id, resource_key, period_start, status),
    CONSTRAINT fk_crm_usage_transactions_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_crm_usage_transactions_user FOREIGN KEY (created_by) REFERENCES users(id) ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS crm_subscription_history (
    id             INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id      INT UNSIGNED NOT NULL,
    from_plan_code VARCHAR(40) NULL,
    to_plan_code   VARCHAR(40) NULL,
    from_status    VARCHAR(30) NULL,
    to_status      VARCHAR(30) NOT NULL,
    reason         VARCHAR(255) NULL,
    metadata_json  LONGTEXT NULL,
    changed_by     INT UNSIGNED NULL,
    changed_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_crm_subscription_history_tenant (tenant_id, changed_at),
    CONSTRAINT fk_crm_subscription_history_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_crm_subscription_history_user FOREIGN KEY (changed_by) REFERENCES users(id) ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS inbound_webhooks (
    id             INT UNSIGNED NOT NULL AUTO_INCREMENT,
    crm_tenant_id  INT UNSIGNED NOT NULL,
    token_hash     CHAR(64) NOT NULL,
    token_hint     VARCHAR(8) NOT NULL,
    created_by     INT UNSIGNED NULL,
    created_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_used_at   DATETIME NULL,
    use_count      INT NOT NULL DEFAULT 0,

    PRIMARY KEY (id),
    UNIQUE KEY uq_inbound_webhooks_tenant (crm_tenant_id),
    UNIQUE KEY uq_inbound_webhooks_token (token_hash),
    CONSTRAINT fk_inbound_webhooks_tenant FOREIGN KEY (crm_tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS integration_connect_codes (
    id             INT UNSIGNED NOT NULL AUTO_INCREMENT,
    crm_tenant_id  INT UNSIGNED NOT NULL,
    source_system  VARCHAR(40) NOT NULL,
    code_hash      CHAR(64) NOT NULL,
    created_by     INT UNSIGNED NULL,
    expires_at     DATETIME NOT NULL,
    used_at        DATETIME NULL,
    created_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    UNIQUE KEY uq_integration_connect_codes_hash (code_hash),
    KEY idx_integration_connect_codes_tenant (crm_tenant_id, source_system),
    CONSTRAINT fk_integration_connect_codes_tenant FOREIGN KEY (crm_tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

SET FOREIGN_KEY_CHECKS = 1;

-- ============================================================
-- Existing database upgrade helpers
-- ============================================================
-- The Flask app has small SQLite-only startup migrations for columns
-- added during the project. This MySQL block keeps an older teammate
-- database in sync when this schema is re-run in Workbench.

DROP PROCEDURE IF EXISTS add_column_if_missing;
DELIMITER //
CREATE PROCEDURE add_column_if_missing(
    IN table_name_in VARCHAR(64),
    IN column_name_in VARCHAR(64),
    IN column_definition_in TEXT
)
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = table_name_in
          AND COLUMN_NAME = column_name_in
    ) THEN
        SET @ddl = CONCAT('ALTER TABLE `', table_name_in, '` ADD COLUMN `', column_name_in, '` ', column_definition_in);
        PREPARE stmt FROM @ddl;
        EXECUTE stmt;
        DEALLOCATE PREPARE stmt;
    END IF;
END//
DELIMITER ;

DROP PROCEDURE IF EXISTS add_index_if_missing;
DELIMITER //
CREATE PROCEDURE add_index_if_missing(
    IN table_name_in VARCHAR(64),
    IN index_name_in VARCHAR(64),
    IN index_ddl_in TEXT
)
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = table_name_in
          AND INDEX_NAME = index_name_in
    ) THEN
        SET @ddl = index_ddl_in;
        PREPARE stmt FROM @ddl;
        EXECUTE stmt;
        DEALLOCATE PREPARE stmt;
    END IF;
END//
DELIMITER ;

DROP PROCEDURE IF EXISTS modify_column_if_exists;
DELIMITER //
CREATE PROCEDURE modify_column_if_exists(
    IN table_name_in VARCHAR(64),
    IN column_name_in VARCHAR(64),
    IN column_definition_in TEXT
)
BEGIN
    IF EXISTS (
        SELECT 1
        FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = table_name_in
          AND COLUMN_NAME = column_name_in
    ) THEN
        SET @ddl = CONCAT('ALTER TABLE `', table_name_in, '` MODIFY COLUMN `', column_name_in, '` ', column_definition_in);
        PREPARE stmt FROM @ddl;
        EXECUTE stmt;
        DEALLOCATE PREPARE stmt;
    END IF;
END//
DELIMITER ;

DROP PROCEDURE IF EXISTS drop_check_if_exists;
DELIMITER //
CREATE PROCEDURE drop_check_if_exists(
    IN table_name_in VARCHAR(64),
    IN constraint_name_in VARCHAR(64)
)
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.TABLE_CONSTRAINTS
        WHERE CONSTRAINT_SCHEMA = DATABASE()
          AND TABLE_NAME = table_name_in
          AND CONSTRAINT_NAME = constraint_name_in
          AND CONSTRAINT_TYPE = 'CHECK'
    ) THEN
        SET @ddl = CONCAT('ALTER TABLE `', table_name_in, '` DROP CHECK `', constraint_name_in, '`');
        PREPARE stmt FROM @ddl;
        EXECUTE stmt;
        DEALLOCATE PREPARE stmt;
    END IF;
END//
DELIMITER ;

-- Pipeline stages are tenant-defined, so an old fixed-value status check must
-- be removed rather than recreated. Application validation enforces that a
-- requested status belongs to the current tenant's configured stage list.
DROP PROCEDURE IF EXISTS sync_leads_status_check;
DELIMITER //
CREATE PROCEDURE sync_leads_status_check()
BEGIN
    IF EXISTS (
        SELECT 1
        FROM information_schema.TABLE_CONSTRAINTS
        WHERE CONSTRAINT_SCHEMA = DATABASE()
          AND TABLE_NAME = 'leads'
          AND CONSTRAINT_TYPE = 'CHECK'
          AND CONSTRAINT_NAME = 'chk_leads_status'
    ) THEN
        ALTER TABLE leads DROP CHECK chk_leads_status;
    END IF;
END//
DELIMITER ;

-- Older CRM builds stored the assignee in a text column named
-- assigned_to_id. Use dynamic SQL so a current database that never had
-- that legacy column can run this entire schema without error 1054.
DROP PROCEDURE IF EXISTS migrate_legacy_lead_assignments;
DELIMITER //
CREATE PROCEDURE migrate_legacy_lead_assignments()
BEGIN
    IF EXISTS (
        SELECT 1
        FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = 'leads'
          AND COLUMN_NAME = 'assigned_to_id'
    ) THEN
        SET @dml = 'UPDATE leads l
            LEFT JOIN users u ON u.id = CAST(l.assigned_to_id AS UNSIGNED)
            SET l.assigned_to = u.id
            WHERE l.assigned_to IS NULL
              AND l.assigned_to_id REGEXP ''^[0-9]+$''';
        PREPARE stmt FROM @dml;
        EXECUTE stmt;
        DEALLOCATE PREPARE stmt;
    END IF;
END//
DELIMITER ;

CALL add_column_if_missing('company_settings', 'about_crm', 'TEXT NULL');
CALL add_column_if_missing('company_settings', 'logo_url', 'MEDIUMTEXT NULL');
ALTER TABLE company_settings MODIFY COLUMN logo_url MEDIUMTEXT NULL;
CALL add_column_if_missing('company_settings', 'google_review_url', 'VARCHAR(500) NOT NULL DEFAULT ''https://g.page/r/CXarerFSXX1qEBM/review''');
CALL add_column_if_missing('company_settings', 'google_review_place_id', 'VARCHAR(255) NULL');
CALL add_column_if_missing('company_settings', 'google_review_api_key', 'VARCHAR(255) NULL');
CALL add_column_if_missing('company_settings', 'whatsapp_api_token', 'TEXT NULL');
CALL add_column_if_missing('company_settings', 'whatsapp_phone_number_id', 'VARCHAR(100) NULL');
CALL add_column_if_missing('company_settings', 'gmail_address', 'VARCHAR(190) NULL');
CALL add_column_if_missing('company_settings', 'gmail_app_password', 'VARCHAR(255) NULL');
CALL add_column_if_missing('company_settings', 'course_name_options', 'TEXT NULL');
CALL add_column_if_missing('company_settings', 'internship_name_options', 'TEXT NULL');
CALL add_column_if_missing('company_settings', 'business_service_options', 'TEXT NULL');
CALL add_column_if_missing('company_settings', 'employee_branch_options', 'TEXT NULL');
CALL add_column_if_missing('company_settings', 'employee_department_options', 'TEXT NULL');
CALL add_column_if_missing('company_settings', 'lead_customization_json', 'LONGTEXT NULL');
CALL add_column_if_missing('leads', 'source_channel', 'VARCHAR(20) NULL');
CALL add_column_if_missing('leads', 'lead_type', 'VARCHAR(120) NOT NULL DEFAULT ''Unclassified''');
CALL add_column_if_missing('leads', 'lead_type_status', 'VARCHAR(30) NOT NULL DEFAULT ''pending''');
CALL add_column_if_missing('leads', 'lead_type_error', 'VARCHAR(255) NULL');
CALL add_column_if_missing('leads', 'lead_type_classified_at', 'DATETIME NULL');
CALL add_column_if_missing('leads', 'custom_fields_json', 'LONGTEXT NULL');
CALL add_column_if_missing('customers', 'custom_fields_json', 'LONGTEXT NULL');
CALL add_column_if_missing('tasks', 'custom_fields_json', 'LONGTEXT NULL');
CALL add_column_if_missing('leads', 'lead_form_key', 'VARCHAR(40) NULL');
CALL add_column_if_missing('company_settings', 'ai_followups_enabled', 'TINYINT(1) NOT NULL DEFAULT 0');
CALL add_column_if_missing('company_settings', 'ai_followup_hot_interval_days', 'INT NOT NULL DEFAULT 2');
CALL add_column_if_missing('company_settings', 'ai_followup_warm_interval_days', 'INT NOT NULL DEFAULT 4');
CALL add_column_if_missing('company_settings', 'ai_followup_cold_interval_days', 'INT NOT NULL DEFAULT 5');
CALL add_column_if_missing('company_settings', 'ai_followup_business_hours', 'VARCHAR(40) NOT NULL DEFAULT ''09:00-18:00''');
CALL add_column_if_missing('company_settings', 'ai_followup_working_days', 'VARCHAR(80) NOT NULL DEFAULT ''Mon,Tue,Wed,Thu,Fri,Sat''');
CALL add_column_if_missing('company_settings', 'ai_followup_max_count', 'INT NOT NULL DEFAULT 10');
CALL add_column_if_missing('company_settings', 'ai_followup_stop_after_no_response', 'INT NOT NULL DEFAULT 0');
CALL add_column_if_missing('company_settings', 'ai_followup_preferred_channel', 'VARCHAR(40) NOT NULL DEFAULT ''WhatsApp''');
CALL add_column_if_missing('company_settings', 'ai_followup_llm_model', 'VARCHAR(120) NOT NULL DEFAULT ''llama3-8b-8192''');

CALL add_column_if_missing('tenants', 'deleted_at', 'DATETIME NULL');
CALL add_column_if_missing('users', 'login_id', 'VARCHAR(80) NULL');
CALL add_column_if_missing('users', 'branch', 'VARCHAR(100) NULL');
CALL add_column_if_missing('users', 'phone', 'VARCHAR(40) NULL');
CALL add_column_if_missing('users', 'otp_secret', 'VARCHAR(255) NULL');
CALL add_column_if_missing('users', 'otp_enabled', 'TINYINT(1) NOT NULL DEFAULT 1');
CALL add_column_if_missing('users', 'avatar_url', 'MEDIUMTEXT NULL');
CALL add_column_if_missing('users', 'email_verified_at', 'DATETIME NULL');
CALL add_column_if_missing('users', 'welcome_email_sent_at', 'DATETIME NULL');
CALL add_column_if_missing('users', 'email_verification_required', 'TINYINT(1) NOT NULL DEFAULT 0');
CALL add_column_if_missing('users', 'signup_method', 'VARCHAR(30) NOT NULL DEFAULT ''admin_created''');
CALL add_column_if_missing('users', 'terms_accepted_at', 'DATETIME(6) NULL');
CALL add_column_if_missing('users', 'privacy_accepted_at', 'DATETIME(6) NULL');
CALL add_column_if_missing('users', 'consent_version', 'VARCHAR(30) NULL');
CALL add_column_if_missing('users', 'onboarding_state_json', 'TEXT NULL');
CALL add_column_if_missing('users', 'onboarding_completed_at', 'DATETIME(6) NULL');
CALL add_column_if_missing('oauth_signup_transactions', 'consent_version', 'VARCHAR(30) NOT NULL DEFAULT ''2026-09-29''');
CALL add_column_if_missing('oauth_signup_transactions', 'consent_accepted_at', 'DATETIME(6) NULL');
CALL modify_column_if_exists('users', 'otp_enabled', 'TINYINT(1) NOT NULL DEFAULT 1');
CALL add_column_if_missing('login_otp_challenges', 'send_attempts', 'SMALLINT UNSIGNED NOT NULL DEFAULT 0');
CALL add_column_if_missing('login_otp_challenges', 'delivery_status', 'VARCHAR(20) NOT NULL DEFAULT ''pending''');
CALL add_column_if_missing('login_otp_challenges', 'delivery_channel', 'VARCHAR(20) NOT NULL DEFAULT ''whatsapp''');
CALL add_column_if_missing('login_otp_challenges', 'recipient_hint', 'VARCHAR(190) NULL');
CALL add_column_if_missing('login_otp_challenges', 'meta_message_id', 'VARCHAR(190) NULL');
CALL add_index_if_missing(
    'login_otp_challenges',
    'idx_login_otp_delivery',
    'ALTER TABLE `login_otp_challenges` ADD KEY `idx_login_otp_delivery` (`delivery_status`, `created_at`)'
);
CALL drop_check_if_exists('users', 'chk_users_role');
CALL drop_check_if_exists('role_permissions', 'chk_role_permissions_role');
-- Lead Sources are tenant-defined stable keys; do not restrict them globally.
CALL drop_check_if_exists('leads', 'chk_leads_source');
CALL add_column_if_missing('role_permissions', 'updated_by', 'INT UNSIGNED NULL');
CALL add_column_if_missing('role_permissions', 'updated_at', 'DATETIME NULL');
CALL add_index_if_missing(
    'role_permissions',
    'idx_role_permissions_updated',
    'ALTER TABLE `role_permissions` ADD KEY `idx_role_permissions_updated` (`role`, `updated_at`)'
);
CALL add_index_if_missing(
    'users',
    'uq_users_login_id',
    'ALTER TABLE `users` ADD UNIQUE KEY `uq_users_login_id` (`login_id`)'
);

UPDATE users
SET login_id = LOWER(SUBSTRING_INDEX(email, '@', 1))
WHERE login_id IS NULL OR login_id = '';

CALL add_column_if_missing('leads', 'lead_category', 'VARCHAR(30) NOT NULL DEFAULT ''course''');
CALL add_column_if_missing('leads', 'qualification', 'VARCHAR(190) NULL');
CALL add_column_if_missing('leads', 'program_duration', 'VARCHAR(50) NULL');
CALL add_column_if_missing('leads', 'course_name', 'VARCHAR(190) NULL');
CALL add_column_if_missing('leads', 'internship_name', 'VARCHAR(190) NULL');
CALL add_column_if_missing('leads', 'business_name', 'VARCHAR(190) NULL');
CALL add_column_if_missing('leads', 'business_requirement', 'VARCHAR(190) NULL');
CALL add_column_if_missing('leads', 'tag', 'VARCHAR(50) NOT NULL DEFAULT ''new''');
CALL add_column_if_missing('leads', 'deal_value', 'INT NOT NULL DEFAULT 0');
CALL add_column_if_missing('leads', 'probability', 'TINYINT UNSIGNED NOT NULL DEFAULT 10');
CALL add_column_if_missing('leads', 'expected_close_date', 'DATE NULL');
CALL add_column_if_missing('leads', 'lost_reason', 'VARCHAR(255) NULL');
CALL add_column_if_missing('leads', 'lost_reason_detail', 'TEXT NULL');
CALL add_column_if_missing('leads', 'assigned_to', 'INT UNSIGNED NULL');
CALL add_column_if_missing('leads', 'ai_score', 'TINYINT UNSIGNED NULL');
CALL add_column_if_missing('leads', 'ai_reason', 'TEXT NULL');
CALL add_column_if_missing('leads', 'ai_score_factors', 'TEXT NULL');
CALL add_column_if_missing('leads', 'ai_scored_at', 'DATETIME NULL');
CALL add_column_if_missing('leads', 'ai_next_best_action', 'TEXT NULL');
CALL add_column_if_missing('leads', 'city', 'VARCHAR(190) NULL');
CALL add_column_if_missing('leads', 'last_contacted', 'DATETIME NULL');
CALL add_column_if_missing('leads', 'ai_followup_enabled', 'TINYINT(1) NOT NULL DEFAULT 1');
CALL add_column_if_missing('leads', 'ai_followup_paused_reason', 'VARCHAR(255) NULL');
CALL add_column_if_missing('leads', 'ai_preferred_channel', 'VARCHAR(40) NULL');
CALL add_column_if_missing('leads', 'ai_last_followup_at', 'DATETIME NULL');
CALL add_column_if_missing('leads', 'ai_next_followup_at', 'DATETIME NULL');
CALL add_column_if_missing('leads', 'ai_followup_count', 'INT NOT NULL DEFAULT 0');
CALL add_column_if_missing('leads', 'ai_engagement_score', 'TINYINT UNSIGNED NOT NULL DEFAULT 0');
CALL add_column_if_missing('leads', 'ai_followup_outcome', 'VARCHAR(80) NULL');
CALL add_column_if_missing('leads', 'source_system', 'VARCHAR(40) NULL');
CALL add_column_if_missing('leads', 'external_id', 'VARCHAR(190) NULL');
CALL add_column_if_missing('leads', 'external_created_at', 'DATETIME NULL');
CALL add_column_if_missing('leads', 'destination', 'VARCHAR(190) NULL');
CALL add_column_if_missing('leads', 'travel_date', 'DATE NULL');
CALL add_column_if_missing('leads', 'marketing_opt_in', 'TINYINT(1) NULL');
CALL add_column_if_missing('leads', 'marketing_opt_in_at', 'DATETIME NULL');
CALL add_column_if_missing('leads', 'marketing_opt_in_source', 'VARCHAR(80) NULL');
CALL add_column_if_missing('leads', 'whatsapp_opt_in', 'TINYINT(1) NULL');
CALL add_column_if_missing('leads', 'opted_out', 'TINYINT(1) NOT NULL DEFAULT 0');
CALL add_column_if_missing('leads', 'opted_out_at', 'DATETIME NULL');
CALL add_column_if_missing('leads', 'opted_out_reason', 'VARCHAR(255) NULL');
CALL add_column_if_missing('leads', 'last_marketing_message_at', 'DATETIME NULL');

CALL add_column_if_missing('campaigns', 'agency_id', 'INT NULL');
CALL add_column_if_missing('campaigns', 'template_name', 'VARCHAR(190) NULL');
CALL add_column_if_missing('campaigns', 'template_language', 'VARCHAR(40) NULL');
CALL add_column_if_missing('campaigns', 'template_category', 'VARCHAR(40) NULL');
CALL add_column_if_missing('campaigns', 'template_snapshot', 'JSON NULL');
CALL add_column_if_missing('campaigns', 'variable_mapping', 'JSON NULL');
CALL add_column_if_missing('campaigns', 'header_type', 'VARCHAR(40) NULL');
CALL add_column_if_missing('campaigns', 'media_id', 'VARCHAR(190) NULL');
CALL add_column_if_missing('campaigns', 'media_filename', 'VARCHAR(255) NULL');
CALL add_column_if_missing('campaigns', 'audience_type', 'VARCHAR(40) NOT NULL DEFAULT ''all''');
CALL add_column_if_missing('campaigns', 'audience_filter', 'JSON NULL');
CALL add_column_if_missing('campaigns', 'audience_snapshot', 'JSON NULL');
CALL add_column_if_missing('campaigns', 'started_at', 'DATETIME NULL');
CALL add_column_if_missing('campaigns', 'completed_at', 'DATETIME NULL');
CALL add_column_if_missing('campaigns', 'paused_at', 'DATETIME NULL');
CALL add_column_if_missing('campaigns', 'cancelled_at', 'DATETIME NULL');
CALL add_column_if_missing('campaigns', 'total_count', 'INT NOT NULL DEFAULT 0');
CALL add_column_if_missing('campaigns', 'eligible_count', 'INT NOT NULL DEFAULT 0');
CALL add_column_if_missing('campaigns', 'queued_count', 'INT NOT NULL DEFAULT 0');
CALL add_column_if_missing('campaigns', 'delivered_count', 'INT NOT NULL DEFAULT 0');
CALL add_column_if_missing('campaigns', 'read_count', 'INT NOT NULL DEFAULT 0');
CALL add_column_if_missing('campaigns', 'replied_count', 'INT NOT NULL DEFAULT 0');
CALL add_column_if_missing('campaigns', 'failed_count', 'INT NOT NULL DEFAULT 0');
CALL add_column_if_missing('campaigns', 'skipped_count', 'INT NOT NULL DEFAULT 0');
CALL add_column_if_missing('campaigns', 'opted_out_count', 'INT NOT NULL DEFAULT 0');
CALL add_column_if_missing('campaigns', 'updated_at', 'DATETIME NULL');
CALL drop_check_if_exists('campaigns', 'chk_campaigns_status');
ALTER TABLE campaigns ADD CONSTRAINT chk_campaigns_status CHECK (status IN ('draft', 'validated', 'scheduled', 'queued', 'sending', 'paused', 'completed', 'cancelled', 'failed', 'sent'));

CALL modify_column_if_exists('leads', 'agency_id', 'INT NULL DEFAULT NULL');

CALL add_column_if_missing('tasks', 'reminder_at', 'DATETIME NULL');
CALL add_column_if_missing('tasks', 'recurrence_rule', 'VARCHAR(80) NULL');
CALL add_column_if_missing('tasks', 'recurrence_parent_id', 'INT UNSIGNED NULL');
CALL add_column_if_missing('tasks', 'recurrence_next_due', 'DATE NULL');
CALL add_column_if_missing('tasks', 'reminder_sent_at', 'DATETIME NULL');
CALL add_column_if_missing('tasks', 'meeting_invite_sent_at', 'DATETIME NULL');
CALL add_column_if_missing('tasks', 'dependency_task_id', 'INT UNSIGNED NULL');
CALL add_column_if_missing('tasks', 'meeting_start', 'DATETIME NULL');
CALL add_column_if_missing('tasks', 'meeting_end', 'DATETIME NULL');
CALL add_column_if_missing('tasks', 'meeting_location', 'VARCHAR(255) NULL');

-- AI Chat stores the exact structured answer so ChatGPT-style answer sections,
-- owner-attention points, explicitly requested tables and calculation context remain available when a
-- user reloads query history. Both points and tables use response_data JSON;
-- no separate presentation-only database column is required.
CALL add_column_if_missing('ai_interactions', 'model', 'VARCHAR(100) NULL');
CALL add_column_if_missing('ai_interactions', 'status', 'VARCHAR(30) NOT NULL DEFAULT ''success''');
CALL add_column_if_missing('ai_interactions', 'sources', 'VARCHAR(255) NULL');
CALL add_column_if_missing('ai_interactions', 'response_format', 'VARCHAR(30) NOT NULL DEFAULT ''summary''');
CALL add_column_if_missing('ai_interactions', 'response_data', 'JSON NULL');
CALL add_column_if_missing('ai_interactions', 'row_count', 'INT UNSIGNED NOT NULL DEFAULT 0');
CALL add_column_if_missing('ai_interactions', 'conversation_id', 'VARCHAR(64) NULL');
CALL add_column_if_missing('ai_interactions', 'conversation_title', 'VARCHAR(160) NULL');
CALL add_column_if_missing('ai_interactions', 'is_pinned', 'TINYINT(1) NOT NULL DEFAULT 0');

-- Consolidate the retired AI Copilot permission key into the current AI Chat
-- key without overwriting an already configured AI Chat permission.
INSERT IGNORE INTO role_permissions (tenant_id, role, page_key, action, allowed, updated_by, updated_at)
SELECT tenant_id, role, 'ai_chat', action, allowed, updated_by, updated_at
FROM role_permissions
WHERE page_key = 'ai_copilot';

DELETE FROM role_permissions WHERE page_key = 'ai_copilot';

UPDATE ai_interactions
SET conversation_id = CONCAT('legacy-', id),
    conversation_title = LEFT(TRIM(prompt), 80)
WHERE conversation_id IS NULL OR conversation_id = '';

CALL add_index_if_missing(
    'leads',
    'idx_leads_expected_close',
    'ALTER TABLE `leads` ADD KEY `idx_leads_expected_close` (`expected_close_date`)'
);

CALL add_index_if_missing(
    'leads',
    'idx_leads_status_lost_reason',
    'ALTER TABLE `leads` ADD KEY `idx_leads_status_lost_reason` (`status`, `lost_reason`)'
);

CALL add_index_if_missing(
    'leads',
    'idx_leads_ai_next_followup',
    'ALTER TABLE `leads` ADD KEY `idx_leads_ai_next_followup` (`ai_next_followup_at`)'
);

CALL add_index_if_missing(
    'leads',
    'uq_leads_source_external',
    'ALTER TABLE `leads` ADD UNIQUE KEY `uq_leads_source_external` (`tenant_id`, `source_system`, `external_id`)'
);

-- Period-aware owner reporting: cohort status/category performance, employee
-- lead accountability and completed-task execution.
CALL add_index_if_missing(
    'leads',
    'idx_leads_report_period_status_category',
    'ALTER TABLE `leads` ADD KEY `idx_leads_report_period_status_category` (`created_at`, `status`, `lead_category`)'
);

CALL add_index_if_missing(
    'leads',
    'idx_leads_report_owner_period',
    'ALTER TABLE `leads` ADD KEY `idx_leads_report_owner_period` (`assigned_to`, `created_at`, `status`)'
);

CALL add_index_if_missing(
    'leads',
    'idx_leads_report_owner_status_contact',
    'ALTER TABLE `leads` ADD KEY `idx_leads_report_owner_status_contact` (`assigned_to`, `status`, `last_contacted`)'
);

CALL add_index_if_missing(
    'leads',
    'idx_leads_report_conversion_velocity',
    'ALTER TABLE `leads` ADD KEY `idx_leads_report_conversion_velocity` (`status`, `updated_at`, `created_at`)'
);

CALL add_index_if_missing(
    'tasks',
    'idx_tasks_reminder',
    'ALTER TABLE `tasks` ADD KEY `idx_tasks_reminder` (`reminder_at`)'
);

CALL add_index_if_missing(
    'ai_interactions',
    'idx_ai_interactions_user_created',
    'ALTER TABLE `ai_interactions` ADD KEY `idx_ai_interactions_user_created` (`user_id`, `created_at`)'
);

CALL add_index_if_missing(
    'ai_interactions',
    'idx_ai_interactions_conversation',
    'ALTER TABLE `ai_interactions` ADD KEY `idx_ai_interactions_conversation` (`user_id`, `conversation_id`, `created_at`)'
);

CALL add_index_if_missing(
    'message_logs',
    'idx_message_logs_recipient_sent',
    'ALTER TABLE `message_logs` ADD KEY `idx_message_logs_recipient_sent` (`recipient_type`, `recipient_id`, `sent_at`)'
);

CALL add_index_if_missing(
    'notifications',
    'idx_notifications_user_read_created',
    'ALTER TABLE `notifications` ADD KEY `idx_notifications_user_read_created` (`user_id`, `is_read`, `created_at`)'
);

CALL sync_leads_status_check();

UPDATE company_settings
SET google_review_url = 'https://g.page/r/CXarerFSXX1qEBM/review'
WHERE id = 1
  AND (google_review_url IS NULL OR google_review_url = '' OR google_review_url = 'https://g.page/r/example');

UPDATE company_settings
SET internship_name_options = 'AI Internship\nML / Data Science\nWeb Development Internship'
WHERE id = 1
  AND (internship_name_options IS NULL OR internship_name_options = '');

UPDATE company_settings
SET business_service_options = 'AI Product Development\nDigital Marketing\nAI Consulting\nWebsite Development\nSoftware Development'
WHERE id = 1
  AND (business_service_options IS NULL OR business_service_options = '');

UPDATE company_settings
SET employee_branch_options = 'Coimbatore\nChennai\nBengaluru\nRemote'
WHERE employee_branch_options IS NULL OR employee_branch_options = '';

UPDATE company_settings
SET employee_department_options = 'Sales\nMarketing\nSupport\nManagement\nTraining\nOperations'
WHERE employee_department_options IS NULL OR employee_department_options = '';

UPDATE leads
SET program_duration = NULL
WHERE lead_category != 'internship';

-- Standardize historical free-text loss reasons for reliable dashboard
-- grouping while retaining the original wording in lost_reason_detail.
UPDATE leads
SET lost_reason_detail = COALESCE(NULLIF(TRIM(lost_reason_detail), ''), NULLIF(TRIM(lost_reason), ''))
WHERE status = 'lost'
  AND lost_reason IS NOT NULL
  AND TRIM(lost_reason) != ''
  AND lost_reason NOT IN (
      'Payment too high', 'Timing issue', 'Family issue', 'Chose a competitor',
      'No response', 'Not interested', 'Not a good fit', 'Other'
  );

UPDATE leads
SET lost_reason = CASE
    WHEN lost_reason IS NULL OR TRIM(lost_reason) = '' THEN 'Other'
    WHEN LOWER(TRIM(lost_reason)) IN (
        'payment too high', 'timing issue', 'family issue', 'chose a competitor',
        'no response', 'not interested', 'not a good fit', 'other'
    ) THEN CASE LOWER(TRIM(lost_reason))
        WHEN 'payment too high' THEN 'Payment too high'
        WHEN 'timing issue' THEN 'Timing issue'
        WHEN 'family issue' THEN 'Family issue'
        WHEN 'chose a competitor' THEN 'Chose a competitor'
        WHEN 'no response' THEN 'No response'
        WHEN 'not interested' THEN 'Not interested'
        WHEN 'not a good fit' THEN 'Not a good fit'
        ELSE 'Other'
    END
    WHEN LOWER(lost_reason) REGEXP 'payment|price|pricing|cost|budget|expensive|fee' THEN 'Payment too high'
    WHEN LOWER(lost_reason) REGEXP 'timing|not now|later|delay|schedule|busy' THEN 'Timing issue'
    WHEN LOWER(lost_reason) REGEXP 'family|parent|personal reason' THEN 'Family issue'
    WHEN LOWER(lost_reason) REGEXP 'competitor|another provider|other provider|alternative' THEN 'Chose a competitor'
    WHEN LOWER(lost_reason) REGEXP 'no response|not responding|unresponsive|unreachable|no reply' THEN 'No response'
    WHEN LOWER(lost_reason) REGEXP 'not interested|declined|changed mind' THEN 'Not interested'
    WHEN LOWER(lost_reason) REGEXP 'not qualified|not a fit|not suitable|requirement mismatch|ineligible' THEN 'Not a good fit'
    ELSE 'Other'
END
WHERE status = 'lost';

UPDATE leads
SET lost_reason = NULL,
    lost_reason_detail = NULL
WHERE status != 'lost';

UPDATE leads
SET source = CASE LOWER(source)
    WHEN 'website' THEN 'website'
    WHEN 'chatbot' THEN 'chatbot'
    WHEN 'whatsapp' THEN 'whatsapp'
    WHEN 'email' THEN 'email'
    WHEN 'inperson' THEN 'inperson'
    WHEN 'in person' THEN 'inperson'
    ELSE 'website'
END;

CALL migrate_legacy_lead_assignments();

INSERT INTO customers (tenant_id, lead_id, name, phone, email, company, service, status, assigned_to, notes, created_at, updated_at)
SELECT l.tenant_id, l.id, l.name, l.phone, l.email, COALESCE(l.company, l.business_name), l.service, 'active', l.assigned_to, l.notes, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
FROM leads l
WHERE l.status = 'won'
  AND NOT EXISTS (SELECT 1 FROM customers c WHERE c.lead_id = l.id);

CALL add_index_if_missing(
    'customers',
    'uq_customers_lead_id',
    'ALTER TABLE `customers` ADD UNIQUE KEY `uq_customers_lead_id` (`lead_id`)'
);

CALL add_index_if_missing(
    'customers',
    'idx_customers_scope_status_contact',
    'ALTER TABLE `customers` ADD KEY `idx_customers_scope_status_contact` (`assigned_to`, `status`, `last_contact`)'
);

CALL add_index_if_missing(
    'tasks',
    'idx_tasks_scope_status_due',
    'ALTER TABLE `tasks` ADD KEY `idx_tasks_scope_status_due` (`assigned_to`, `status`, `due_date`)'
);

CALL add_index_if_missing(
    'tasks',
    'idx_tasks_report_completed',
    'ALTER TABLE `tasks` ADD KEY `idx_tasks_report_completed` (`status`, `completed_at`, `assigned_to`)'
);

DROP PROCEDURE IF EXISTS sync_leads_status_check;
DROP PROCEDURE IF EXISTS migrate_legacy_lead_assignments;
DROP PROCEDURE IF EXISTS drop_check_if_exists;
DROP PROCEDURE IF EXISTS modify_column_if_exists;
DROP PROCEDURE IF EXISTS add_index_if_missing;
DROP PROCEDURE IF EXISTS add_column_if_missing;

-- User accounts are intentionally not inserted by the schema. Run seed.py
-- with explicit INITIAL_ADMIN_* environment values to bootstrap a new system.

INSERT INTO roles (`key`, label, description, is_system, is_active)
VALUES
    ('admin', 'Administrator', 'Full CRM access', 1, 1),
    ('staff', 'Staff', 'Standard employee access', 1, 1)
ON DUPLICATE KEY UPDATE
    label = VALUES(label), description = VALUES(description), is_system = 1, is_active = 1;

DELETE FROM role_permissions WHERE page_key IN ('programs', 'projects', 'support');

INSERT IGNORE INTO role_permissions (role, page_key, action, allowed)
VALUES
    ('admin', 'dashboard', 'view', 1),
    ('admin', 'leads', 'view', 1), ('admin', 'leads', 'create', 1), ('admin', 'leads', 'update', 1), ('admin', 'leads', 'delete', 1), ('admin', 'leads', 'assign', 1), ('admin', 'leads', 'convert', 1), ('admin', 'leads', 'classify', 1),
    ('admin', 'customers', 'view', 1), ('admin', 'customers', 'create', 1), ('admin', 'customers', 'update', 1), ('admin', 'customers', 'delete', 1), ('admin', 'customers', 'export', 1), ('admin', 'customers', 'send_review', 1), ('admin', 'customers', 'sync_review', 1),
    ('admin', 'tasks', 'view', 1), ('admin', 'tasks', 'create', 1), ('admin', 'tasks', 'update', 1), ('admin', 'tasks', 'delete', 1), ('admin', 'tasks', 'assign', 1), ('admin', 'tasks', 'complete', 1),
    ('admin', 'notifications', 'view', 1), ('admin', 'notifications', 'update', 1),
    ('admin', 'calendar', 'view', 1), ('admin', 'calendar', 'schedule', 1),
    ('admin', 'ai_chat', 'view', 1), ('admin', 'ai_chat', 'ask', 1),
    ('admin', 'ai_followups', 'view', 1), ('admin', 'ai_followups', 'generate', 1), ('admin', 'ai_followups', 'send', 1), ('admin', 'ai_followups', 'run', 1),
    ('admin', 'workflows', 'view', 1), ('admin', 'workflows', 'manage', 1),
    ('admin', 'campaigns', 'view', 1), ('admin', 'campaigns', 'create', 1), ('admin', 'campaigns', 'update', 1), ('admin', 'campaigns', 'send', 1), ('admin', 'campaigns', 'schedule', 1), ('admin', 'campaigns', 'pause', 1), ('admin', 'campaigns', 'cancel', 1), ('admin', 'campaigns', 'export', 1), ('admin', 'campaigns', 'manage_templates', 1),
    ('admin', 'communication', 'view', 1), ('admin', 'communication', 'send', 1),
    ('admin', 'whatsapp_messages', 'view', 1),
    ('admin', 'reports', 'view', 1), ('admin', 'reports', 'export', 1),
    ('admin', 'employees', 'view', 1), ('admin', 'employees', 'create', 1), ('admin', 'employees', 'update', 1), ('admin', 'employees', 'delete', 1),
    ('admin', 'settings', 'view', 1), ('admin', 'settings', 'update', 1), ('admin', 'settings', 'manage', 1),
    ('staff', 'dashboard', 'view', 1),
    ('staff', 'leads', 'view', 1), ('staff', 'leads', 'create', 1), ('staff', 'leads', 'update', 1), ('staff', 'leads', 'delete', 0), ('staff', 'leads', 'assign', 0), ('staff', 'leads', 'convert', 1), ('staff', 'leads', 'classify', 1),
    ('staff', 'customers', 'view', 1), ('staff', 'customers', 'create', 0), ('staff', 'customers', 'update', 1), ('staff', 'customers', 'delete', 0), ('staff', 'customers', 'export', 0), ('staff', 'customers', 'send_review', 1), ('staff', 'customers', 'sync_review', 1),
    ('staff', 'tasks', 'view', 1), ('staff', 'tasks', 'create', 1), ('staff', 'tasks', 'update', 1), ('staff', 'tasks', 'delete', 0), ('staff', 'tasks', 'assign', 0), ('staff', 'tasks', 'complete', 1),
    ('staff', 'notifications', 'view', 1), ('staff', 'notifications', 'update', 1),
    ('staff', 'calendar', 'view', 1), ('staff', 'calendar', 'schedule', 1),
    ('staff', 'ai_chat', 'view', 1), ('staff', 'ai_chat', 'ask', 1),
    ('staff', 'ai_followups', 'view', 1), ('staff', 'ai_followups', 'generate', 1), ('staff', 'ai_followups', 'send', 1), ('staff', 'ai_followups', 'run', 0),
    ('staff', 'workflows', 'view', 0), ('staff', 'workflows', 'manage', 0),
    ('staff', 'campaigns', 'view', 0), ('staff', 'campaigns', 'create', 0), ('staff', 'campaigns', 'update', 0), ('staff', 'campaigns', 'send', 0), ('staff', 'campaigns', 'schedule', 0), ('staff', 'campaigns', 'pause', 0), ('staff', 'campaigns', 'cancel', 0), ('staff', 'campaigns', 'export', 0), ('staff', 'campaigns', 'manage_templates', 0),
    ('staff', 'communication', 'view', 1), ('staff', 'communication', 'send', 1),
    ('staff', 'whatsapp_messages', 'view', 1),
    ('staff', 'reports', 'view', 0), ('staff', 'reports', 'export', 0),
    ('staff', 'employees', 'view', 0), ('staff', 'employees', 'create', 0), ('staff', 'employees', 'update', 0), ('staff', 'employees', 'delete', 0),
    ('staff', 'settings', 'view', 0), ('staff', 'settings', 'update', 0), ('staff', 'settings', 'manage', 0);

INSERT INTO company_settings
    (
        id,
        tenant_id,
        tagline,
        about_crm,
        phone,
        gst_number,
        google_review_url,
        google_review_place_id,
        google_review_api_key,
        whatsapp_api_token,
        whatsapp_phone_number_id,
        gmail_address,
        gmail_app_password,
        course_name_options,
        internship_name_options,
        business_service_options,
        employee_branch_options,
        employee_department_options
    )
VALUES
    (
        1,
        1,
        'AI training, automation and product engineering',
        'DigiDARA AI Powered CRM manages leads, customers, tasks, campaigns, communication and revenue reporting for Digidara Technologies.',
        '+91 98765 43210',
        '33ABCDE1234F1Z5',
        'https://g.page/r/CXarerFSXX1qEBM/review',
        '',
        '',
        '',
        '1234567890',
        'info@digidaratechnologies.com',
        '',
        '',
        'AI Internship\nML / Data Science\nWeb Development Internship',
        'AI Product Development\nDigital Marketing\nAI Consulting\nWebsite Development\nSoftware Development',
        'Coimbatore\nChennai\nBengaluru\nRemote',
        'Sales\nMarketing\nSupport\nManagement\nTraining\nOperations'
    )
ON DUPLICATE KEY UPDATE
    tagline = VALUES(tagline),
    about_crm = VALUES(about_crm),
    phone = VALUES(phone),
    gst_number = VALUES(gst_number),
    google_review_url = VALUES(google_review_url),
    internship_name_options = VALUES(internship_name_options),
    business_service_options = VALUES(business_service_options);

-- Integration credentials are intentionally not stored in source control.
-- These inactive records provide the correct JSON structure for a new setup.
-- Enter secrets in CRM Settings > Company & Integrations, environment
-- variables, or update the matching database rows during deployment.
INSERT IGNORE INTO integrations (tenant_id, name, type, is_active, config, agency_id)
VALUES
    (
        1,
        'Gmail',
        'email',
        0,
        JSON_OBJECT(
            'use_tls', TRUE,
            'smtp_host', 'smtp.gmail.com',
            'smtp_port', 587,
            'from_email', 'vini535353@gmail.com',
            'app_password', ''
        ),
        2
    ),
    (
        1,
        'WhatsApp',
        'whatsapp',
        0,
        JSON_OBJECT(
            'api_key', '',
            'api_url', 'https://graph.facebook.com/v19.0',
            'app_secret', '',
            'verify_token', '',
            'sender_number', '957554507448611',
            'template_namespace', '',
            'login_otp_template', 'staff_login_otp',
            'template_language', 'en',
            'login_otp_url_button', TRUE
        ),
        2
    );

UPDATE integrations
SET config = JSON_SET(
    config,
    '$.sender_number', '957554507448611',
    '$.login_otp_template', 'staff_login_otp',
    '$.template_language', 'en',
    '$.login_otp_url_button', TRUE
)
WHERE agency_id = 2 AND type = 'whatsapp';

-- Notification and task assignment flow:
-- Notifications are shown only in the authenticated topbar bell. The
-- backend API remains at /api/notifications for list/read operations.
--
-- The Communication page sends permission-scoped single and bulk customer
-- WhatsApp messages and records each delivery in message_logs.
--
-- When a task is created or reassigned from the CRM, the backend writes:
-- 1. notifications.type = 'task_assigned' for the assigned user
-- 2. message_logs.recipient_type = 'employee' with template_used = 'Task assignment'
--
-- The topbar bell reads only the logged-in user's notifications and uses
-- the user/read/created composite index for recent and unread views.

-- Quick check after running:
-- SHOW DATABASES;
-- USE digidara_crm13;
-- SHOW TABLES;
-- SELECT id, name, email, role FROM users;


CREATE TABLE IF NOT EXISTS account_tokens (
    id INT UNSIGNED NOT NULL AUTO_INCREMENT,
    tenant_id INT UNSIGNED NOT NULL,
    user_id INT UNSIGNED NOT NULL,
    token_hash VARCHAR(64) NOT NULL,
    email_hash VARCHAR(64) NOT NULL,
    purpose VARCHAR(20) NOT NULL,
    expires_at DATETIME NOT NULL,
    consumed_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_account_tokens_hash (token_hash),
    KEY idx_account_tokens_tenant (tenant_id),
    KEY idx_account_tokens_user (user_id),
    CONSTRAINT fk_account_tokens_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id),
    CONSTRAINT fk_account_tokens_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS integration_receipts (
 id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
 crm_tenant_id INT UNSIGNED NOT NULL,
 source_system VARCHAR(40) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL,
 event_id VARCHAR(190) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL,
 result_json LONGTEXT NOT NULL,
 created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE KEY uq_integration_receipt_event (crm_tenant_id, source_system, event_id),
 FOREIGN KEY (crm_tenant_id) REFERENCES tenants(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Guided WhatsApp workspace ownership (23 October 2026)
CREATE TABLE IF NOT EXISTS whatsapp_connections (
    tenant_id INT UNSIGNED NOT NULL,
    waba_id VARCHAR(64) NOT NULL,
    phone_number_id VARCHAR(64) NOT NULL,
    display_phone_number VARCHAR(80) NOT NULL,
    business_name VARCHAR(255) NOT NULL DEFAULT '',
    connected_at DATETIME NULL,
    PRIMARY KEY (tenant_id),
    UNIQUE KEY uq_whatsapp_connection_waba (waba_id),
    UNIQUE KEY uq_whatsapp_connection_phone (phone_number_id),
    CONSTRAINT fk_whatsapp_connection_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Human lead calls (31 October 2026)
CREATE TABLE IF NOT EXISTS lead_calls (
	id VARCHAR(36) NOT NULL,
	tenant_id INTEGER UNSIGNED NOT NULL,
	lead_id INTEGER UNSIGNED,
	staff_id INTEGER UNSIGNED NOT NULL,
	initiator_id INTEGER UNSIGNED NOT NULL,
	staff_name TEXT NOT NULL,
	initiator_name TEXT NOT NULL,
	lead_name TEXT NOT NULL,
	staff_phone VARCHAR(20) NOT NULL,
	lead_phone VARCHAR(20) NOT NULL,
	caller_id VARCHAR(20) NOT NULL,
	idempotency_key VARCHAR(64) NOT NULL,
	active_lead_key VARCHAR(80),
	active_staff_key VARCHAR(80),
	status VARCHAR(32) NOT NULL,
	outcome VARCHAR(32),
	staff_status VARCHAR(32),
	lead_status VARCHAR(32),
	staff_request_id VARCHAR(80),
	staff_call_id VARCHAR(80),
	lead_call_id VARCHAR(80),
	created_at DATETIME NOT NULL,
	staff_answered_at DATETIME,
	connected_at DATETIME,
	ended_at DATETIME,
	duration_seconds INTEGER,
	end_requested BOOL NOT NULL,
	last_error VARCHAR(200),
	recording_id VARCHAR(100),
	recording_status VARCHAR(24) NOT NULL,
	recording_path TEXT,
	transcript MEDIUMTEXT,
	analysis_json MEDIUMTEXT,
	processing_status VARCHAR(24) NOT NULL,
	processing_attempts INTEGER NOT NULL,
	job_due_at DATETIME,
	job_lease_until DATETIME,
	job_token VARCHAR(36),
	PRIMARY KEY (id),
	CONSTRAINT uq_lead_call_request UNIQUE (tenant_id, idempotency_key),
	FOREIGN KEY(tenant_id) REFERENCES tenants (id),
	FOREIGN KEY(lead_id) REFERENCES leads (id) ON DELETE SET NULL,
	FOREIGN KEY(staff_id) REFERENCES users (id),
	FOREIGN KEY(initiator_id) REFERENCES users (id),
	UNIQUE (active_lead_key),
	UNIQUE (active_staff_key),
	UNIQUE (staff_call_id),
	UNIQUE (lead_call_id),
	KEY ix_lead_call_jobs (processing_status, job_due_at),
	KEY ix_lead_calls_lead_id (lead_id),
	KEY ix_lead_calls_live (ended_at, created_at),
	KEY ix_lead_calls_tenant_id (tenant_id)
) ENGINE=InnoDB CHARSET=utf8mb4;
