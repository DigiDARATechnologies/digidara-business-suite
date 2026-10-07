# Tenant isolation correction — 7 October 2026

## Corrected paths

- The legacy WhatsApp database has no tenant column. Its sync, session list,
  and history endpoints now deny access unless `WHATSAPP_BOT_CRM_TENANT_ID`
  explicitly matches the authenticated workspace. The default is `0` (disabled).
- Inbound integrations require a `tenant_sync_sources` mapping for both the
  source system and source tenant ID. Unmapped rows appear in `skipped` and are
  never inserted. Check this result even when the batch returns HTTP 200.
- Outbound Voice AI/chatbot sync and Voice AI calling require the authenticated
  workspace's source mapping. Global source tenant IDs are no longer fallbacks.
- Follow-up context, templates, history, counters, manual scheduler runs,
  company settings, message delivery, and activity logs use the lead's tenant.
- Tenant WhatsApp/Gmail credentials take precedence. Environment credentials
  are legacy-tenant-only fallbacks; other tenants require their own credentials.
- AI chatbot message delivery passes the tenant explicitly. Regression checks
  cover cross-tenant reads, conversation mutation, and action confirmation.

## Local bug correction

Closing a lead while submitting blank date fields could trigger an ORM
autoflush before date conversion, resulting in HTTP 500. Dates are now parsed
before assigning values to the lead. Invalid dates return HTTP 400 without
saving changes. This failure was reproduced and covered by a regression test.

## Deployment and incident follow-up

Deploy the backend changes and restart the backend and scheduler processes.
Environment changes require a full restart, not only a development reload.
Leave the legacy bot connector disabled until ownership of its whole database
is verified. Do not assign a shared database to multiple CRM tenants.

Provision `tenant_sync_sources` using verified source-system/workspace pairs.
Source names used by the sync buttons are `voice_ai` and `chatbot`.
Each tenant must configure its own sending credentials and approved templates.

Previously imported records are not automatically removed by this code fix.
The four reported imports (lead IDs 116–119 in local tenant 3) need an incident
review and authorized cleanup, including related messages and AI history.
No production records were removed during this work.

The testing-server screenshots contain HTTP statuses only. Its backend
traceback and failed request response are still required to determine whether
its 500s share the reproduced date bug or have another cause. Local access logs
show expired access-token 401s recovering after refresh. WhatsApp quick-send
502s retain the provider error in the response and tenant-scoped message log.
