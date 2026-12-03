-- CRM subscription catalogue v2 foundation.
-- Additive and safe to re-run. Existing tenants remain on legacy_v1 until an
-- authorized administrator explicitly assigns a new catalogue plan.
SET NAMES utf8mb4;

SET @has_entitlement_version = (SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'tenants' AND COLUMN_NAME = 'entitlement_version');
SET @statement = IF(@has_entitlement_version = 0,
  "ALTER TABLE tenants ADD COLUMN entitlement_version VARCHAR(30) NOT NULL DEFAULT 'legacy_v1' AFTER extra_user_count",
  'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

SET @has_subscription_started_at = (SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'tenants' AND COLUMN_NAME = 'subscription_started_at');
SET @statement = IF(@has_subscription_started_at = 0,
  'ALTER TABLE tenants ADD COLUMN subscription_started_at DATETIME NULL AFTER entitlement_version',
  'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

SET @has_primary_admin = (SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'users' AND COLUMN_NAME = 'is_primary_admin');
SET @statement = IF(@has_primary_admin = 0,
  'ALTER TABLE users ADD COLUMN is_primary_admin TINYINT(1) NOT NULL DEFAULT 0 AFTER is_active',
  'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

SET @has_monthly_price = (SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'crm_plans' AND COLUMN_NAME = 'monthly_price_paise');
SET @statement = IF(@has_monthly_price = 0,
  'ALTER TABLE crm_plans ADD COLUMN monthly_price_paise INT NULL AFTER price_paise',
  'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

SET @has_annual_price = (SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'crm_plans' AND COLUMN_NAME = 'annual_price_paise');
SET @statement = IF(@has_annual_price = 0,
  'ALTER TABLE crm_plans ADD COLUMN annual_price_paise INT NULL AFTER monthly_price_paise',
  'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

SET @has_catalogue_version = (SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'crm_plans' AND COLUMN_NAME = 'catalogue_version');
SET @statement = IF(@has_catalogue_version = 0,
  "ALTER TABLE crm_plans ADD COLUMN catalogue_version VARCHAR(30) NOT NULL DEFAULT 'legacy_v1' AFTER annual_price_paise",
  'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

SET @has_sort_order = (SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'crm_plans' AND COLUMN_NAME = 'sort_order');
SET @statement = IF(@has_sort_order = 0,
  'ALTER TABLE crm_plans ADD COLUMN sort_order INT NOT NULL DEFAULT 0 AFTER catalogue_version',
  'SELECT 1');
PREPARE prepared_statement FROM @statement;
EXECUTE prepared_statement;
DEALLOCATE PREPARE prepared_statement;

CREATE TABLE IF NOT EXISTS crm_features (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `key` VARCHAR(100) NOT NULL,
  name VARCHAR(120) NOT NULL,
  area VARCHAR(50) NOT NULL,
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_crm_features_key (`key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS crm_plan_features (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  plan_code VARCHAR(40) NOT NULL,
  feature_key VARCHAR(100) NOT NULL,
  included TINYINT(1) NOT NULL DEFAULT 1,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_crm_plan_feature (plan_code, feature_key),
  KEY idx_crm_plan_features_plan (plan_code, included),
  CONSTRAINT fk_crm_plan_features_plan FOREIGN KEY (plan_code) REFERENCES crm_plans(code) ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT fk_crm_plan_features_feature FOREIGN KEY (feature_key) REFERENCES crm_features(`key`) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS crm_plan_limits (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  plan_code VARCHAR(40) NOT NULL,
  resource_key VARCHAR(80) NOT NULL,
  limit_value BIGINT NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_crm_plan_limit (plan_code, resource_key),
  CONSTRAINT fk_crm_plan_limits_plan FOREIGN KEY (plan_code) REFERENCES crm_plans(code) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS crm_tenant_usage (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  tenant_id INT UNSIGNED NOT NULL,
  resource_key VARCHAR(80) NOT NULL,
  period_start DATETIME NOT NULL,
  period_end DATETIME NOT NULL,
  used_quantity BIGINT NOT NULL DEFAULT 0,
  reserved_quantity BIGINT NOT NULL DEFAULT 0,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_crm_tenant_usage_period (tenant_id, resource_key, period_start),
  KEY idx_crm_tenant_usage_lookup (tenant_id, resource_key, period_end),
  CONSTRAINT fk_crm_tenant_usage_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS crm_usage_transactions (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  tenant_id INT UNSIGNED NOT NULL,
  resource_key VARCHAR(80) NOT NULL,
  operation VARCHAR(80) NOT NULL,
  idempotency_key VARCHAR(190) NOT NULL,
  quantity BIGINT NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'reserved',
  period_start DATETIME NOT NULL,
  period_end DATETIME NOT NULL,
  metadata_json LONGTEXT NULL,
  created_by INT UNSIGNED NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_crm_usage_transaction_key (tenant_id, resource_key, idempotency_key),
  KEY idx_crm_usage_transactions_period (tenant_id, resource_key, period_start, status),
  CONSTRAINT fk_crm_usage_transactions_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE CASCADE,
  CONSTRAINT fk_crm_usage_transactions_user FOREIGN KEY (created_by) REFERENCES users(id) ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS crm_subscription_history (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  tenant_id INT UNSIGNED NOT NULL,
  from_plan_code VARCHAR(40) NULL,
  to_plan_code VARCHAR(40) NULL,
  from_status VARCHAR(30) NULL,
  to_status VARCHAR(30) NOT NULL,
  reason VARCHAR(255) NULL,
  metadata_json LONGTEXT NULL,
  changed_by INT UNSIGNED NULL,
  changed_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_crm_subscription_history_tenant (tenant_id, changed_at),
  CONSTRAINT fk_crm_subscription_history_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON UPDATE CASCADE ON DELETE CASCADE,
  CONSTRAINT fk_crm_subscription_history_user FOREIGN KEY (changed_by) REFERENCES users(id) ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Mark exactly one deterministic existing admin as the protected owner. This
-- does not deactivate or demote any existing user.
UPDATE users u
JOIN (
  SELECT tenant_id, MIN(id) AS primary_admin_id
  FROM users
  WHERE role = 'admin'
  GROUP BY tenant_id
) selected ON selected.primary_admin_id = u.id
SET u.is_primary_admin = 1
WHERE u.is_primary_admin = 0;
