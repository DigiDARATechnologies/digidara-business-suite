-- Forward-only expansion of the AI action audit trail.
ALTER TABLE ai_action_logs
    ADD COLUMN risk_level VARCHAR(20) NOT NULL DEFAULT 'medium' AFTER result_summary,
    ADD COLUMN original_instruction TEXT NULL AFTER summary,
    ADD COLUMN requester_role VARCHAR(40) NULL AFTER original_instruction,
    ADD COLUMN permission_page VARCHAR(40) NULL AFTER risk_level,
    ADD COLUMN permission_action VARCHAR(40) NULL AFTER permission_page,
    ADD COLUMN idempotency_key VARCHAR(80) NULL AFTER permission_action,
    ADD COLUMN confirmed_by INT UNSIGNED NULL AFTER idempotency_key,
    ADD COLUMN confirmed_at DATETIME NULL AFTER confirmed_by,
    ADD COLUMN cancelled_at DATETIME NULL AFTER confirmed_at,
    ADD COLUMN failed_at DATETIME NULL AFTER cancelled_at,
    ADD COLUMN expires_at DATETIME NULL AFTER failed_at,
    ADD COLUMN before_snapshot JSON NULL AFTER expires_at,
    ADD COLUMN after_snapshot JSON NULL AFTER before_snapshot,
    ADD UNIQUE KEY uq_ai_action_logs_idempotency (tenant_id, requested_by, idempotency_key),
    ADD CONSTRAINT fk_ai_action_logs_confirmed_by FOREIGN KEY (confirmed_by)
        REFERENCES users(id) ON UPDATE CASCADE ON DELETE SET NULL;
