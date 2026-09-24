-- Reverts 20260924_tenant_link_confirmation_up.sql. Back up first.
-- Links that were never approved (pending / rejected) are DELETED; the old
-- schema cannot represent them.
SET NAMES utf8mb4;

DELETE FROM tenant_sync_sources WHERE status <> 'active';
ALTER TABLE tenant_sync_sources
    DROP COLUMN confirmed_at,
    DROP COLUMN confirmed_by,
    DROP COLUMN owner_email,
    DROP COLUMN status;
