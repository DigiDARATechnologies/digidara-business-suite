-- Run once with CRM web/bot/workers stopped, after a database backup.
-- Keep legacy definitions, and give every tenant independent system roles.
-- Preserve custom roles for their existing users and tenant administrators
-- who configured them. Copy existing allowed flags to avoid changing access.
ALTER TABLE roles ADD COLUMN tenant_id INT UNSIGNED NOT NULL DEFAULT 1;
ALTER TABLE role_permissions ADD COLUMN tenant_id INT UNSIGNED NOT NULL DEFAULT 1;
ALTER TABLE roles DROP INDEX uq_roles_key,
    ADD UNIQUE KEY uq_roles_tenant_key (tenant_id, `key`),
    ADD CONSTRAINT fk_roles_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id)
        ON UPDATE CASCADE ON DELETE CASCADE;
ALTER TABLE role_permissions DROP INDEX uq_role_permissions_scope,
    ADD UNIQUE KEY uq_role_permissions_scope (tenant_id, role, page_key, action),
    ADD KEY idx_role_permissions_tenant (tenant_id),
    ADD CONSTRAINT fk_role_permissions_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(id)
        ON UPDATE CASCADE ON DELETE CASCADE;

START TRANSACTION;
INSERT INTO roles (tenant_id, `key`, label, description, is_system, is_active, created_at)
SELECT t.id, r.`key`, r.label, r.description, r.is_system, r.is_active, r.created_at
FROM tenants t JOIN roles r ON r.tenant_id = 1
WHERE t.id <> 1 AND (
    r.is_system = 1 OR r.`key` IN ('admin', 'staff', 'employee')
    OR EXISTS (SELECT 1 FROM users u WHERE u.tenant_id = t.id AND u.role = r.`key`)
    OR EXISTS (SELECT 1 FROM role_permissions p JOIN users u ON u.id = p.updated_by
        WHERE p.tenant_id = 1 AND p.role = r.`key` AND u.tenant_id = t.id)
);
INSERT INTO role_permissions (tenant_id, role, page_key, action, allowed, updated_by, updated_at)
SELECT r.tenant_id, p.role, p.page_key, p.action, p.allowed,
    CASE WHEN u.tenant_id = r.tenant_id THEN p.updated_by ELSE NULL END, p.updated_at
FROM roles r JOIN role_permissions p ON p.tenant_id = 1 AND p.role = r.`key`
LEFT JOIN users u ON u.id = p.updated_by
WHERE r.tenant_id <> 1;
-- A tenant's audit fields must not expose an administrator from another tenant.
UPDATE role_permissions p LEFT JOIN users u ON u.id = p.updated_by
SET p.updated_by = NULL
WHERE p.updated_by IS NOT NULL AND (u.id IS NULL OR u.tenant_id <> p.tenant_id);
COMMIT;
