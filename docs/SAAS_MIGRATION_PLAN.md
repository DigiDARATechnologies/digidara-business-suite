# DigiDARA People SaaS Migration Plan

> Phase 1 implementation status (2026-09-03): the additive migration, TenantContext, initial RBAC/audit, employee/self-service isolation, private documents, activation provisioning, secret validation, AI SQL kill switch and legacy Express production disablement are implemented. Real MySQL migration rehearsal remains required before production deployment; remaining HR controllers must be tenant-converted before Tenant B is enabled.

> Phase 2A status: isolated MySQL 8.0.41 migration/idempotency and data validation pass. Existing payroll, approvals, notifications, aggregations, activity, resignation and scheduled database operations are tenant-converted. Per-tenant integration/messaging configuration and durable job execution remain Phase 2B blockers.

## Guardrails

- Preserve the React/Flask/MySQL application and existing HR behavior.
- Use additive, ordered, reversible migrations where practical; never depend on runtime `ALTER TABLE` in production.
- Treat the existing DigiDARA company as the first tenant only after a data-owner confirms that all existing rows belong to it.
- Each phase has an exit gate. Do not expose a second tenant until all tenant isolation gates pass.
- Database backups, restore rehearsal, document inventory, and rollback runbooks precede production backfill.

## Phase 0 — decisions and baseline (current approval gate)

Deliverables: approve the audit/architecture; confirm Flask ownership and quarantine `server/`; obtain sanitized live schema/cardinality; classify sensitive fields/files; decide global identity/membership behavior; identify payroll source of truth; document deployment topology and integrations.

Tests: capture current API/UI smoke journeys for login, employee CRUD, attendance/check-in, leave, payroll, documents, settings, resignation, chatbot, notifications. Establish a hermetic MySQL test database.

Exit: decisions recorded, test environment repeatable, secrets rotated if this workspace `.env` contained production material, and unsupported privacy/security claims corrected or approved.

## Phase 1 — migration and security scaffolding

Add a migration tool/ledger appropriate for Flask + MySQL. Extract startup DDL from `backend/db.py` into ordered baseline migrations while retaining temporary compatibility checks. Add structured errors/logging and production config validation that fails closed for critical secrets.

Create request IDs, audit writer, hashed/rotating refresh-token families, account/session revocation, consistent password policy, and shared rate-limit interface. Add unit/API test harness and CI baseline.

Exit: migration applies to empty and representative legacy DB, rollback/forward recovery is documented, existing smoke tests pass.

## Phase 2 — tenant/control-plane schema (dark launch)

Add `tenants`, memberships, roles/permissions, onboarding, plans/features/subscriptions/overrides/usage, audit, integration mappings, and tenant profile tables. Create one disabled/default plan as configuration, not code branches.

Add nullable `tenant_id` to every tenant-owned table and tenant-first indexes. Seed a legacy tenant and backfill in bounded transactional batches. Validate orphan counts and parent/child tenant consistency. Then make tenant IDs non-null and strengthen constraints.

Do not create Tenant B yet.

Exit: zero unowned tenant rows, checksums/counts reconcile, rollback rehearsal succeeds.

## Phase 3 — TenantContext and centralized authorization

Bind sessions to an active membership selected server-side. Middleware loads user, membership, tenant status, roles, permissions, and entitlements. Add centralized permission and data-scope policy. Introduce tenant-required repositories and migrate route modules domain by domain.

Recommended order: employees/users → documents → payroll/payments → attendance/check-ins → leave/approvals → resignations/activity → notifications/events/settings → reports/analytics → jobs/integrations → chatbot.

For each module, add Tenant A/Tenant B list, get, create, update, delete, export, and guessed-ID tests before moving to the next.

Exit: static review finds no route-level raw access to tenant-owned tables outside approved repositories; all cross-tenant tests return non-disclosing failures.

## Phase 4 — self-service and file boundary

Introduce `/api/me` operations deriving employee ID from membership. Remove trust in form/query/body employee IDs. Migrate local documents to private storage after mapping each file to tenant/employee and scanning/classifying it. Replace public file prefixes with authorized downloads.

Exit: no sensitive file is public; upload validates size, extension, detected MIME/magic bytes, filename, checksum, and scan status; document audit tests pass.

## Phase 5 — RBAC, platform admin, onboarding, tenant configuration

Seed system roles: Company Admin, HR Admin, Payroll Manager, Manager, Employee. Support custom tenant roles through permission mappings. Add separate Platform Super Admin assignments with MFA-ready/step-up policy and audited support access.

Implement resumable onboarding and tenant-specific branch/department/timezone/currency/work-week/holiday/attendance/leave/payroll/notification configuration. Remove singleton and hard-coded company assumptions gradually with compatibility fallbacks only during migration.

Exit: role/permission matrix tests pass; a normal tenant can onboard without DB intervention; Platform Super Admin cannot silently enter tenant scope.

## Phase 6 — subscriptions and entitlements

Implement centralized effective-entitlement evaluation and server-side gates. Add trial/active/past_due/suspended/cancelled state behavior. Meter employee/storage/AI usage with idempotent events. Payment-provider integration remains behind a signed/idempotent webhook adapter when selected.

Exit: plan changes affect features through configuration; no `if plan == ...` checks; tenant suspension and grace policy are tested.

## Phase 7 — privacy, retention, audit, and security operations

Implement notice versions, mandatory acknowledgements vs optional consent, data-principal request workflow, scoped export, private expiring artifacts, reviewed erasure/anonymization, session invalidation, and retention execution with legal holds. Extend append-oriented audit coverage to payroll, exports, documents, privilege/settings/subscription/platform actions.

Add security headers/CSP/HSTS at the correct proxy/application layer, shared rate limits, webhook signatures, encrypted sensitive fields/key rotation, backup restore tests, alerts, SAST, dependency and secret scanning.

Exit: privacy workflows and retention exceptions are tested; audit events are complete but masked; security gates pass.

## Phase 8 — jobs/integrations and production readiness

Move APScheduler work to a single durable worker/scheduler, tenant-scope every job, add locks/idempotency/retries/dead-letter handling. Rework HikCentral mappings and remove shared default passwords. Verify WhatsApp/email tenant routing and signatures.

Run load tests, migration rehearsal, penetration test, incident tabletop, backup restoration, observability dashboards, deployment/rollback exercise, and staged tenant rollout.

Exit: all first-milestone definition-of-done checks pass and Tenant B is enabled only after release sign-off.

## Phase 9 — AI foundation (after isolation sign-off)

Disable/remove LLM-generated SQL. Add intent router, typed tool registry, policy retrieval, approval engine, AI audit/evaluation, provider abstraction, redaction and cost/usage controls. Start with read-only HR Copilot tools, then add carefully approved write flows. Specialized agents follow the requested P1/P2/P3 roadmap.

Exit: every tool independently enforces tenant, role, permission, data scope, entitlement, and approval; adversarial prompt/tenant-leak tests pass.

## Mandatory two-tenant release test matrix

Create Tenant A Admin/HR/Manager/Employee and Tenant B Admin/HR/Employee. For every tenant-owned domain test direct IDs, list filters, alternate identifiers/email, nested resources, bulk actions, exports, downloads, reports, job payloads, cache keys, notifications, webhooks, AI conversations, knowledge retrieval, and tool execution. Include same numeric-looking IDs where possible and verify both response and database side effects.

## Rollout and rollback

Use expand/backfill/validate/enforce/contract migrations. Dual-write only when monitored and reconciliation-tested. Feature-flag tenant enforcement internally, but never expose multiple tenants while enforcement is optional. Take backup before each production schema stage; rollback application code only while schema remains backward compatible. Financial/audit records are never casually deleted during rollback.

## Proposed first implementation slice after approval

1. Establish migration/test tooling and freeze `backend/db.py` schema mutation.
2. Add tenant/membership/RBAC/audit schema and backfill one legacy tenant.
3. Add `TenantContext` and tenant-aware employee repository.
4. Secure `/employees` and `/me` employee access with two-tenant IDOR tests.
5. Apply the pattern to documents and make downloads private.

This slice creates the enforceable pattern before bulk route conversion and is small enough to review and roll back safely.
