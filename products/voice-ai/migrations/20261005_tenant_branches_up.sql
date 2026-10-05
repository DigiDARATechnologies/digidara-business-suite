-- Each tenant's branches / contact points (name, city, address, phone, hours,
-- map link). Always given to the live-call model in full, never retrieved:
-- call 238 (2026-10-05) missed the office address three times through
-- transcript-keyword retrieval. Managed by each tenant through
-- /tenant-knowledge-base/branches. Applied automatically by init_db() too.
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
);
