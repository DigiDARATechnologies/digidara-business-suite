# Phase F2 — Tenant-owned integration configuration

## Starting state and boundary

Branch: product/people. Starting HEAD: 4df5dda648ebfe2bd0ad436c2b7f04f2f54e3c36. Initial working tree was clean; Phase A–F1 commits were present. Only DigiDARA People is changed. No client/UI work, external-ID mapping, new provider execution, webhooks, scheduler redesign, or delivery activation is included.

## Inventory before F2

| Integration | Credentials / configuration | Ownership and destinations before | Execution before |
| --- | --- | --- | --- |
| HikCentral PostgreSQL | Process environment PG_HOST, PG_PORT, PG_DB, PG_USER, PG_PASS; Config reads values | LEGACY_INTEGRATION_OWNER_SLUG selected one active tenant; employee lookups scoped to it | Existing API sync and F1 durable scheduler; attendance dedupe; no tenant config row |
| WhatsApp Cloud | Global WHATSAPP_TOKEN, PHONE_NUMBER_ID, templates, language and recipient environment values | Global numbers were not proof of tenant recipient ownership; company identity came from Config.COMPANY_NAME | Phase D blocked every sender before outbound I/O |
| AiSensy | No active AiSensy provider client found | No tenant ownership model | No active execution; F2 permits metadata representation only |
| SMTP email | MAIL_SERVER, MAIL_PORT, MAIL_USERNAME, MAIL_PASSWORD, MAIL_DEFAULT_SENDER | Platform account-security mail targets the account being provisioned/recovered; public contact mail targets the platform inbox | Existing SMTP delivery. This is not a tenant-controlled notification integration |
| Groq | GROQ_API_KEY / legacy spelling and global public-assistant model settings | Phase D public assistant uses approved public context; private HR AI remains contained | Existing public-only assistant; no tenant-private AI activation in F2 |
| WhatsApp webhook | Global VERIFY_TOKEN for legacy GET; POST body discarded | No tenant webhook ownership/verification | Unchanged; webhook verification is F4 |

SMTP failure logging previously included raw exception text. F2 replaces those messages with fixed codes in the operational mail service and public contact handler. Authentication email behavior and recipient derivation are preserved.

## Migration 007_phase_f2_integrations

The next migration number was determined from the existing 000–006 chain.

### tenant_integrations

Columns: id, tenant_id, integration_type, provider, display_name, enabled, status, config_json, secret_ref, created_by, updated_by, created_at, updated_at.

- Tenant foreign key uses the existing BIGINT type.
- One record per (tenant_id, integration_type).
- Supported pairs: hikcentral/hikcentral_postgres; whatsapp/whatsapp_cloud; whatsapp/aisensy; email/smtp.
- A unique secret_ref permits only one owner of legacy_hikcentral_env, including when disabled.
- A CHECK restricts that reference to the HikCentral PostgreSQL integration. Other configurations have no bound secret source.
- A unique (tenant_id,id) parent key supports destination ownership enforcement.
- No plaintext or encrypted credential values are stored. No homemade encryption is introduced.

### tenant_integration_destinations

Columns: id, tenant_id, integration_id, destination_type, destination_value, label, enabled, verified, created_by, updated_by, created_at, updated_at.

The composite foreign key (tenant_id,integration_id) requires the destination and integration to belong to the same tenant. APIs permit destinations only for WhatsApp. The only F2 type is whatsapp_phone, in canonical +country-number form (7–15 digits, nonzero country prefix).

Duplicates are rejected within (tenant, integration, destination type, value). The same number can be independently recorded by another tenant, but this does not verify ownership for either tenant. No global recipient is imported, inferred or used as fallback. There is no delete endpoint; disable records to preserve their identity/history.

## Template and identity metadata

Templates stay inside the integration's config_json rather than a separate table. Strict allowlists reject unknown fields at every nested level.

- HikCentral config is an empty object; connection routing remains the explicitly bound legacy environment source.
- WhatsApp permits company_name and templates keyed by attendance_daily / leave_application.
- Email permits company_name, sender_name and notification template metadata.
- Each template permits provider_template_id, language and enabled.
- Provider and integration type are immutable after creation. Arbitrary URLs, headers, tokens, passwords, secret references and unstructured metadata are not accepted.

Attendance previews now use the current tenant's WhatsApp metadata. Missing company metadata falls back to that tenant's name, never the global company variable. Missing/disabled template metadata yields no provider template identifier, never the global default. This changes identity/config resolution only, not attendance calculations.

## Secrets and compatibility precedence

F2 uses an opaque, fixed source identifier with environment-backed resolution for the single legacy HikCentral source. It is not a general environment-variable lookup API. Clients cannot submit or change the identifier, and APIs return only the safe credential-source category, not the identifier or secret values.

Runtime order is:

1. Resolve an enabled READY HikCentral integration belonging to an active tenant.
2. Confirm the fixed legacy source binding, and the requested tenant when supplied.
3. Resolve only the existing PG environment settings internally.
4. If the binding/configuration is missing or disabled, fail closed before provider I/O.

The API, F1 scheduler owner selection, and sync service all use this gate. The sync service holds a shared database lock on the ownership row through its existing transaction, so a configuration disable cannot commit halfway through a running transaction. F1 occurrence identity, claims, retries, resignation behavior and scheduling remain unchanged.

LEGACY_INTEGRATION_OWNER_SLUG is now bootstrap-only, not a runtime fallback. Changing it cannot transfer ownership or override a disabled record. Environment credential rotation remains operator-managed and requires the established process restart/configuration refresh. Vault integration and per-tenant credential storage/rotation remain deferred.

## Backfill and operator steps

Migration 007 looks for the exact active tenant identified by Config.LEGACY_INTEGRATION_OWNER_SLUG (existing compatibility default: digidara). If it exists, it creates the legacy HikCentral binding, preserving the existing enabled integration. If it does not exist, it creates no binding and runtime use fails closed.

Backfill never replaces an existing integration, transfers a bound source, re-enables a disabled row, or creates WhatsApp recipients. Migration reruns preserve existing metadata and enable state.

Apply migrations with the existing deployment migration step before starting the updated application/scheduler. No API or scheduler creates schema at runtime. The existing Compose owner variable is passed to backend and scheduler; .env.example documents its bootstrap-only role.

If initial ownership was unavailable, an authorized operator can call services.integration_config.bootstrap_legacy_hikcentral(conn, exact_owner_slug) on the intended database and commit, after establishing the owner independently. The helper is migration/operator-only and is not exposed by an API. It still refuses transfer or overwrite through its insert-only semantics. Ownership transfer and recovery of deliberately removed bindings are not automatic features.

## Configuration APIs and RBAC

All endpoints require the existing integrations.manage permission. COMPANY_ADMIN and PLATFORM_SUPER_ADMIN can act only within their authenticated current tenant; HR_ADMIN and EMPLOYEE are denied. No client tenant selector is used. Body fields such as tenant_id are rejected; query tenant_id has no effect. Foreign IDs return 404 without exposing their configuration.

| Endpoint | Behavior |
| --- | --- |
| GET /api/integrations | List current tenant configurations |
| POST /api/integrations | Create a disabled configuration |
| GET /api/integrations/{id} | Read current tenant configuration |
| PATCH /api/integrations/{id} | Update display_name, replace allowed config metadata, enable/disable |
| GET /api/integrations/{id}/destinations | List owned destinations |
| POST /api/integrations/{id}/destinations | Create an unverified owned destination |
| PATCH /api/integrations/{id}/destinations/{destination_id} | Update label/value or enable/disable |

PATCH is included in the existing CORS allowlist for browser configuration clients; preflight succeeds and unauthenticated PATCH remains rejected. Responses use success/data or a fixed error code. Conflicts are 409; invalid metadata is 400; unavailable configuration storage is 503. No request values, driver exceptions or secrets are echoed in error responses or logs.

Example WhatsApp configuration body:

    {
      "integration_type": "whatsapp",
      "provider": "whatsapp_cloud",
      "display_name": "People notifications",
      "config": {
        "company_name": "Tenant Company",
        "templates": {
          "attendance_daily": {
            "provider_template_id": "attendance_daily",
            "language": "en",
            "enabled": true
          }
        }
      }
    }

Create it disabled, then add an owned destination. Enabling WhatsApp configuration requires at least one enabled destination. This is metadata readiness only: status remains CONFIGURED and execution_enabled remains false. Actual sending stays blocked independently of those flags.

A destination starts verified=false. Clients cannot set verified. Changing its number clears previous verification. The internal destination resolver returns only enabled, verified destinations of an enabled integration in an active tenant, with no global fallback. There is no verification endpoint or delivery consumer in F2.

## Audit and transactional behavior

Mutations are tenant-scoped transactions. Destination changes and integration enable checks lock the parent integration to serialize concurrent configuration updates. Audit events are written after commit using a fixed action, numeric resource ID and authenticated actor/tenant context. No submitted metadata, destination numbers or secrets are included in audit bodies. Audit failure is contained and cannot turn an already committed change into a failed response.

Platform authentication/activation/reset email continues using its existing SMTP configuration; tenant email metadata does not redirect those messages or grant access to platform credentials. Tenant SMTP execution is not implemented.

## Validation

- Fresh/non-root migration, F1 upgrade, bootstrap ambiguity and rerun subset: 3 passed.
- API/tenant/security subset: 31 passed.
- HikCentral/WhatsApp/SMTP compatibility subset: 10 passed.
- Complete F2 targeted suite: **47 passed**, no failures or skips, 44.05 seconds.
- Python compilation: 86 files passed. Flask import and health response passed (HTTP 200); all four integration URL patterns registered.
- Compose config --quiet: passed with synthetic settings.
- Docker build: BLOCKED at offline prerequisites; python:3.12-slim is not cached. No dependency download or repeated build attempt was made. Current source was tested in the cached backend runtime.
- Additional offline API checks: PATCH CORS preflight passed (200, allowed origin/method) and unauthenticated PATCH was rejected (401).
- Frontend/client tests and frontend build: not run; no frontend changes.
- Requested Phase A–F2 + tenancy regression: **330 passed**, 0 failed, 0 skipped, 212.76 seconds; run once.
  - Phase A: 64 passed.
  - Phase B: 27 passed.
  - Phase C: 42 passed.
  - Phase D: 31 passed.
  - Phase E: 56 passed.
  - Phase F1: 40 passed.
  - Phase F2: 47 passed.
  - Tenancy: 23 passed.
- Fresh schema, F1 upgrade, migration rerun and non-root schema owner: passed.
- Two-tenant configuration/destination isolation, database foreign key and source uniqueness: passed.
- Full backend: **364 passed**, 0 failed, 0 skipped, 183.84 seconds; run once. This preserves the 317-test F1 baseline and adds 47 F2 tests.

All database testing uses disposable MySQL 8.4 with the existing trigger-creation setting, synthetic credentials, and forbidden external I/O fixtures. Provider calls are mocked. No production data, live provider, UI changes or external downloads are required.

## Known limits and deferred work

- Only one tenant can use the single legacy HikCentral credential source. Other tenants may save disabled metadata but cannot bind or activate that source.
- WhatsApp/AiSensy configuration does not authorize sending. Verified ownership, webhook security and delivery idempotency are not implemented.
- Email metadata does not activate tenant SMTP delivery; existing platform security mail stays platform-owned.
- Config fields are non-secret metadata. No secret upload, vault, encryption, secret rotation API or arbitrary provider configuration is implemented.
- F3: external-ID mappings, per-tenant execution/routing and mapped sync remain deferred.
- F4: webhook signatures, replay protection, delivery idempotency, receipts and final integration hardening remain deferred.
- Payroll, leave, geofence, attendance races, AI reporting semantics, rate limiting, full deployment hardening and sibling products remain out of scope.

## Changed files and review state

New: migration 007, services/integration_config.py, routes/integrations.py, tests/security/test_phase_f2_integrations.py, and this report.

Modified: .env.example; app.py; scheduler.py; routes/sync.py; routes/whatsapp.py; services/sync_service.py; services/attendance_report_service.py; services/mail_service.py; services/whatsapp_service.py; tests/security/test_phase_c.py; tests/security/test_phase_f1_jobs.py.

Existing Phase C tests explicitly seed/identify the database ownership record, retaining the owner-isolation assertions. F1's schema assertion accepts later migrations while continuing to require migration 006. No regression tests were removed.

Changes remain uncommitted. No push, merge, deployment, sibling-product change or live external integration contact. F2 is the stopping boundary; F3 has not begun.

## Final git and resource checks

- 16 People files: 11 modified and 5 new. Tracked diff: 48 insertions and 45 deletions, plus the five new files.
- git diff --check and new-file whitespace checks passed.
- Disposable validation containers and MySQL storage were removed.
- No frontend/sibling-product changes, production/live provider contact, commit, push, merge or deployment.
- F2 implementation and backend validation are complete. Docker image-build validation remains blocked by offline prerequisites. F3/F4 remain deferred.
