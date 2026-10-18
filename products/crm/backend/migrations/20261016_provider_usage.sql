-- Separately metered provider usage for WhatsApp, AI and Voice AI. Safe to re-run.
SET NAMES utf8mb4;

CREATE TABLE IF NOT EXISTS crm_usage_events (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  tenant_id INT UNSIGNED NOT NULL,
  service VARCHAR(30) NOT NULL,
  usage_type VARCHAR(50) NOT NULL,
  units DECIMAL(12,4) NOT NULL DEFAULT 1,
  provider_cost_paise INT NOT NULL DEFAULT 0,
  customer_charge_paise INT NOT NULL DEFAULT 0,
  external_id VARCHAR(190) NULL,
  metadata_json LONGTEXT NULL,
  occurred_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_crm_usage_external (tenant_id, service, external_id),
  KEY idx_crm_usage_tenant_date (tenant_id, occurred_at),
  CONSTRAINT fk_crm_usage_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
