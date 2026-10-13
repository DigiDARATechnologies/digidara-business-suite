-- MANUAL, AFTER BACKUP AND APPROVAL. Never delete/reassign conflicting links.
-- Must return zero rows before running the ALTER below:
SELECT crm_tenant_id, source_system, COUNT(*) AS duplicates
FROM tenant_sync_sources GROUP BY crm_tenant_id, source_system HAVING COUNT(*) > 1;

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
-- The ALTER fails closed if duplicates exist. Run once; inspect SHOW INDEX on retry.
ALTER TABLE tenant_sync_sources ADD UNIQUE KEY uq_crm_tenant_sync_source (crm_tenant_id, source_system);
