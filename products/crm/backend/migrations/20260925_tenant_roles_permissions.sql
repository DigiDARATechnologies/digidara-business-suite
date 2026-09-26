-- Back up the database before running. Existing global roles and permission
-- choices belong to the legacy tenant (id 1); other tenants start with
-- separately seeded system roles and default permissions on backend startup.
-- Run once, before deploying backend code that requires tenant_id.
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
