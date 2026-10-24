-- Manual CRM migration. Back up the database before applying. No existing rows are changed.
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
