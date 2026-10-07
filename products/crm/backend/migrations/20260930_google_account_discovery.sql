-- Allow Google sign-in to identify the user before resolving their tenant.
-- Existing tenant-specific OAuth transactions continue to work unchanged.
ALTER TABLE oauth_login_transactions
    MODIFY COLUMN tenant_id INT UNSIGNED NULL;
