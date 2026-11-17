-- Enable the Tely call-button product for the verified DigiDARA Technologies
-- workspace. Product visibility is tenant-scoped, so every user in this
-- workspace receives it while unrelated customer workspaces remain excluded.
-- Future purchasers are enabled by adding the same active integration row for
-- their tenant through the product-purchase provisioning flow.

INSERT INTO integrations (
    tenant_id, name, type, is_active, config, agency_id, created_at, updated_at
)
SELECT
    u.tenant_id,
    'Tely Calling',
    'tely',
    1,
    JSON_OBJECT(),
    NULL,
    CURRENT_TIMESTAMP,
    CURRENT_TIMESTAMP
FROM users u
WHERE LOWER(TRIM(u.email)) = 'digidaratechnologies@gmail.com'
  AND NOT EXISTS (
      SELECT 1
      FROM integrations existing
      WHERE existing.tenant_id = u.tenant_id
        AND existing.type = 'tely'
  )
LIMIT 1;
