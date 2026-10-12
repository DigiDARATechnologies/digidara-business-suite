-- Incoming lead webhook (Settings -> Connected Products -> Incoming webhook).
-- Back up the database first. Idempotent (safe to re-run).
--
-- One private URL per workspace: /api/integrations/inbound/<token>. Only the
-- SHA-256 of the token is stored; the full URL is shown once when generated.
SET NAMES utf8mb4;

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
