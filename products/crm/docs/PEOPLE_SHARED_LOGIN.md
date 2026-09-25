# People → CRM shared login tenant mapping

People signs a short-lived token after a password login with one active tenant
membership. The token now includes `people_tenant_id`. CRM accepts it only
when `tenant_sync_sources` explicitly maps that People tenant to an active CRM
tenant. Missing or unmapped tenant claims are denied; there is no tenant 1
fallback for authentication.

Provision one reviewed mapping per company before enabling shared login:

```sql
INSERT INTO tenant_sync_sources (source_system, source_tenant_id, crm_tenant_id)
VALUES ('people', '<People tenant ID>', <CRM tenant ID>);
```

Verify the company identity on both sides before executing this SQL. Do not
assume the numeric IDs match across databases. The unique index on
`(source_system, source_tenant_id)` prevents one People tenant mapping to two
CRM tenants. Keep a database backup and review existing mappings before edits.

Deploy the CRM receiver first so old, tenant-less tokens fail closed. Then
deploy the People token issuer. Until both sides are updated and a mapping is
present, the shared-login handoff will be denied; normal CRM password, OTP,
and Google login are unaffected.

New SSO-provisioned users receive standard `employee` access. A People admin
role does not create a CRM admin; grant CRM admin explicitly inside the mapped
CRM tenant. Existing CRM accounts retain their CRM-assigned roles. Audit any
previously SSO-provisioned tenant 1 accounts separately rather than deleting
or demoting users automatically.
