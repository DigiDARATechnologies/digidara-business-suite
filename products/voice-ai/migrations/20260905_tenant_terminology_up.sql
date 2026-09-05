-- Business Suite architecture decision: the canonical SaaS isolation
-- concept across all DigiDARA products is "tenant" (tenant_id,
-- tenant_memberships), not "organization". This migration renames Voice
-- AI's existing, real organization-based multi-tenancy to that
-- terminology. It is a rename, not a redesign: every row, every foreign
-- key, and every unique/index constraint that already enforced tenant
-- isolation under the name "organization" continues to enforce the exact
-- same isolation under the name "tenant" after this runs.
--
-- MUST run before deploying application code that expects tenants/
-- tenant_id (see app/database/db.py's init_db() docstring and
-- docs/engineering-handbook/DEPLOYMENT_GUIDE.md). Deploying the new code
-- against a database that has not yet run this migration would make
-- init_db() create a second, empty `tenants` table alongside the real
-- `organizations` table instead of recognizing them as the same entity.

-- 1. The tenant root table itself. RENAME TABLE preserves all rows and
--    keeps every existing foreign key pointed at the same table under its
--    new name (MySQL/InnoDB updates FK metadata automatically on rename).
RENAME TABLE organizations TO tenants;

-- 2. organization_id -> tenant_id on every table that owns tenant-scoped
--    data. RENAME COLUMN preserves all existing values and keeps indexes
--    that reference the column working over its new name.
ALTER TABLE app_users               RENAME COLUMN organization_id TO tenant_id;
ALTER TABLE assistant_chat_messages RENAME COLUMN organization_id TO tenant_id;
ALTER TABLE campaigns               RENAME COLUMN organization_id TO tenant_id;
ALTER TABLE customers               RENAME COLUMN organization_id TO tenant_id;
ALTER TABLE call_logs               RENAME COLUMN organization_id TO tenant_id;
ALTER TABLE audit_logs              RENAME COLUMN organization_id TO tenant_id;
ALTER TABLE api_credentials         RENAME COLUMN organization_id TO tenant_id;
ALTER TABLE subscriptions           RENAME COLUMN organization_id TO tenant_id;
ALTER TABLE suppression_list        RENAME COLUMN organization_id TO tenant_id;
ALTER TABLE campaign_qa_pairs       RENAME COLUMN organization_id TO tenant_id;
ALTER TABLE bulk_upload_rows            RENAME COLUMN organization_id TO tenant_id;
ALTER TABLE plivo_compliance_applications RENAME COLUMN organization_id TO tenant_id;
ALTER TABLE knowledge_chunks         RENAME COLUMN organization_id TO tenant_id;

-- 3. Rename the handful of indexes whose own name still said "org"/"org_id"
--    (most tenant-owned tables already named their indexes uq_*_tenant_*/
--    idx_*_tenant_* even while the column itself was organization_id, so
--    only these four actually need renaming).
ALTER TABLE knowledge_chunks
    RENAME INDEX uq_org_doc_chunk TO uq_tenant_doc_chunk,
    RENAME INDEX idx_org_lang TO idx_tenant_lang;
ALTER TABLE plivo_compliance_applications
    RENAME INDEX idx_compliance_org TO idx_compliance_tenant;
ALTER TABLE subscriptions
    RENAME INDEX idx_subscriptions_org TO idx_subscriptions_tenant;

-- 4. Canonical membership model: tenant_memberships. Voice AI's existing
--    model (one tenant per user, via app_users.tenant_id) is preserved
--    unchanged as the source of a user's *active* tenant -- nothing about
--    today's single-tenant-per-user behavior changes. This table is
--    additive: it makes a user belonging to multiple tenants possible in
--    the future (matching the People product's tenant_memberships design)
--    without requiring one today.
CREATE TABLE IF NOT EXISTS tenant_memberships (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    tenant_id INT NOT NULL,
    role_code VARCHAR(30) NOT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'active',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_membership_user_tenant (user_id, tenant_id),
    INDEX idx_membership_tenant (tenant_id),
    FOREIGN KEY (user_id) REFERENCES app_users(id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. Backfill: one membership row per existing app_users row, carrying its
--    current tenant_id and role_code forward as an 'active' membership.
--    Idempotent (INSERT IGNORE) so re-running this migration, or running
--    it after some memberships already exist, never duplicates or errors.
INSERT IGNORE INTO tenant_memberships (user_id, tenant_id, role_code, status)
SELECT id, tenant_id, role_code, 'active' FROM app_users;
