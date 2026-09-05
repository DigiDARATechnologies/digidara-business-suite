-- Reverts 20260905_tenant_terminology_up.sql. Restores the organization_id/
-- organizations terminology exactly, including original index names.
-- tenant_memberships is dropped (its data was purely a backfilled
-- derivative of app_users.tenant_id/role_code, so nothing is lost that
-- app_users doesn't already hold).

DROP TABLE IF EXISTS tenant_memberships;

ALTER TABLE subscriptions
    RENAME INDEX idx_subscriptions_tenant TO idx_subscriptions_org;
ALTER TABLE plivo_compliance_applications
    RENAME INDEX idx_compliance_tenant TO idx_compliance_org;
ALTER TABLE knowledge_chunks
    RENAME INDEX uq_tenant_doc_chunk TO uq_org_doc_chunk,
    RENAME INDEX idx_tenant_lang TO idx_org_lang;

ALTER TABLE knowledge_chunks         RENAME COLUMN tenant_id TO organization_id;
ALTER TABLE plivo_compliance_applications RENAME COLUMN tenant_id TO organization_id;
ALTER TABLE bulk_upload_rows            RENAME COLUMN tenant_id TO organization_id;
ALTER TABLE campaign_qa_pairs       RENAME COLUMN tenant_id TO organization_id;
ALTER TABLE suppression_list        RENAME COLUMN tenant_id TO organization_id;
ALTER TABLE subscriptions           RENAME COLUMN tenant_id TO organization_id;
ALTER TABLE api_credentials         RENAME COLUMN tenant_id TO organization_id;
ALTER TABLE audit_logs              RENAME COLUMN tenant_id TO organization_id;
ALTER TABLE call_logs               RENAME COLUMN tenant_id TO organization_id;
ALTER TABLE customers               RENAME COLUMN tenant_id TO organization_id;
ALTER TABLE campaigns               RENAME COLUMN tenant_id TO organization_id;
ALTER TABLE assistant_chat_messages RENAME COLUMN tenant_id TO organization_id;
ALTER TABLE app_users               RENAME COLUMN tenant_id TO organization_id;

RENAME TABLE tenants TO organizations;
