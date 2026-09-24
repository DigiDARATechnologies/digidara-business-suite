-- Reverts 20260924_tenant_scoped_roles_up.sql. Back up first.
-- Roles/permissions of every tenant other than the legacy tenant (id 1) are
-- DELETED: the pre-migration schema can only hold one global set.
SET NAMES utf8mb4;

DELETE FROM role_permissions WHERE tenant_id <> 1;
DELETE FROM roles WHERE tenant_id <> 1;

-- Drop the foreign keys first: they depend on the tenant-leading unique keys.
ALTER TABLE roles DROP FOREIGN KEY fk_roles_tenant;
ALTER TABLE roles DROP KEY uq_roles_tenant_key;
ALTER TABLE roles ADD UNIQUE KEY uq_roles_key (`key`);
ALTER TABLE roles DROP COLUMN tenant_id;

ALTER TABLE role_permissions DROP FOREIGN KEY fk_role_permissions_tenant;
ALTER TABLE role_permissions DROP KEY uq_role_permissions_scope;
ALTER TABLE role_permissions ADD UNIQUE KEY uq_role_permissions_scope (role, page_key, action);
ALTER TABLE role_permissions DROP COLUMN tenant_id;
