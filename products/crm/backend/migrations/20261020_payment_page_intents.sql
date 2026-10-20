-- Links a hosted Razorpay Payment Page capture to the selected CRM plan.
-- Safe to re-run.
SET NAMES utf8mb4;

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
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
