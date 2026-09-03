# DigiDARA People Target SaaS Architecture

## Architectural decision

Retain the React/Vite client, Flask application, and MySQL database as a **modular monolith** for the first major milestone. Do not introduce microservices. Retire the legacy Express server from production after compatibility verification.

The target has three logical planes within one deployable backend initially:

1. **Experience/application plane** — existing employee, attendance, leave, payroll, document, resignation, notification, analytics, and ESS routes.
2. **SaaS control plane** — tenants, memberships, roles, permissions, plans, subscriptions, entitlements, onboarding, usage, platform admin, audit.
3. **AI plane (later)** — typed tools calling the same authorized application services; no generated SQL and no direct writes.

## Request security pipeline

Every protected request must pass this sequence:

`Authenticate session → resolve tenant membership server-side → build TenantContext → verify account/tenant status → authorize permission → verify entitlement → validate input → execute tenant-scoped service/repository → append audit event`

Proposed `TenantContext` fields:

- `tenant_id`, `tenant_slug`, `tenant_status`
- `user_id`, `membership_id`, optional `employee_id`
- effective role IDs and permission set/version
- effective entitlements/version
- request ID, source, IP and user agent metadata
- platform-admin status kept separate from tenant roles

The client may request a tenant switch by membership/slug, but it must never submit an authoritative `tenant_id`. The server resolves the tenant from an authenticated membership and issues or refreshes tenant-bound session context.

## Data model direction

Names are provisional until validated against the live schema.

### Identity and tenancy

- `tenants`: id, name, slug, company_code, status, country, timezone, currency, locale, settings/version, timestamps.
- `tenant_memberships`: tenant_id, user_id, status, employee_id, timestamps; unique `(tenant_id, user_id)`.
- Keep `users` for global identity; remove authorization meaning from its current role enum after migration.
- Convert `company_profile` into a tenant-owned profile keyed uniquely by tenant ID.
- Add normalized `branches` and `departments`; existing employee string fields remain during dual-read migration.

### Authorization

- `roles`: tenant-scoped custom roles plus immutable system-role definitions; platform roles live in a distinct scope.
- `permissions`: stable codes such as `employee.read`.
- `role_permissions` and `membership_roles`.
- Optional constrained grants for manager/team/self data scopes; permissions alone do not imply access to every row.

Platform Super Admin must use separate platform assignments, step-up/MFA state, network/session policy, and an explicit support-access workflow. It is never represented by `users.role = 'Admin'`.

### Plans and entitlements

- `plans`, `plan_features`, `tenant_subscriptions`, `tenant_entitlement_overrides`, `usage_events`.
- A centralized entitlement service computes effective features. Business routes ask `can(feature)`; they never compare plan names.
- Billing webhooks later use verified signatures, provider event IDs, idempotency records, and server-calculated product mapping.

### Onboarding

- `tenant_onboarding`: current state, version, completion percentage, last completed step.
- `tenant_onboarding_steps`: idempotent step results/errors and actor.
- Workflow: organization → company admin membership → profile → branches/departments → employee import → attendance → leave → payroll → readiness → go-live.

### Audit/privacy/security

- append-oriented `audit_events`, tenant-partitionable and field-masked;
- `privacy_notice_versions`, `consent_records`;
- `data_principal_requests`, `data_export_artifacts`, `retention_policies`, erasure execution records;
- session/refresh-token family metadata, MFA methods/challenges/recovery controls;
- integration connections and external identity mappings scoped by tenant;
- durable job execution/idempotency records.

### Existing tenant-owned tables

Add non-null `tenant_id` after a staged backfill to employees, attendance, check-ins, leave, payroll/payments, activity, documents, resignations, notifications, announcements, and events. Retain parent-derived ownership as a consistency check, not as the only boundary. Use composite indexes beginning with tenant ID for high-volume access patterns.

Where MySQL foreign keys can express it safely, use composite parent keys to prevent cross-tenant references. Repository/service validation remains mandatory.

## Tenant-aware data access

Introduce a small repository/query layer around the existing MySQL connector rather than an ORM rewrite. Tenant-owned repository methods require `TenantContext`; no overload without it should exist. Examples:

- `employees.get(ctx, employee_id)` executes `WHERE tenant_id = ? AND id = ?`.
- `leave.cancel(ctx, leave_id, actor)` checks tenant, permission, self/manager scope, and status atomically.
- admin list/report queries always start with tenant predicate and paginate.

Raw SQL remains permitted only behind reviewed repository methods. Add a test/static-check denylist for tenant-owned table access from route modules. Platform/background operations use explicit system contexts and iterate tenants; they never use an unscoped “all rows” helper by default.

Evaluate MySQL views/stored enforcement only after application scoping works. PostgreSQL RLS does not apply to the MySQL system of record and should not be introduced merely because the attendance source uses PostgreSQL.

## API evolution

- Keep current URLs where possible to preserve the UI.
- Derive self-service employee identity from the authenticated membership, ignoring client employee IDs for `/me` operations.
- Add `/api/me/*` resources and migrate the client gradually.
- Return 404 for cross-tenant object probes to avoid confirming existence; use 403 for known in-tenant permission failures.
- Add schema validation, consistent error envelopes/request IDs, pagination, idempotency keys for critical commands, and OpenAPI coverage.
- Frontend permission/entitlement state is presentation only; the server repeats every check.

## Files

Move documents to private object storage with keys such as `tenants/{tenant_id}/employees/{employee_id}/{opaque_id}`. Persist opaque storage keys, original sanitized display name, size, detected MIME, checksum, scan status, classification, uploader, and retention metadata. Downloads require tenant + permission + ownership validation and produce short-lived signed URLs or authorized streaming. Profile images may use a separate visibility classification.

## Jobs and integrations

Move scheduler execution out of web-process startup. A single worker/managed scheduler claims durable, idempotent jobs. Each job carries `tenant_id`, correlation ID, actor/source, and configuration version.

HikCentral configuration becomes per tenant. External employees map through `(tenant_id, integration_connection_id, external_employee_id)`; imports never assign shared passwords. WhatsApp webhooks require provider signature verification and tenant-aware destination routing.

## Observability

Use structured JSON logs with request ID, tenant ID (non-secret), actor ID, route, status, latency, and error code. Never log JWTs, OTPs, credentials, bank/government identifiers, document bodies, or unrestricted AI prompts/results. Add metrics for authentication failures, authorization denials, cross-tenant probes, exports, privilege changes, job failures, webhook rejection, AI tool failure, and subscription enforcement.

## AI architecture after the security foundation

Preserve the current chatbot experience but replace generated SQL with a registry of typed tools. A tool invocation receives an immutable `TenantContext`, validates permission/entitlement/data scope independently, calls existing application services, applies output-field policy, and creates an audit receipt. Write tools use deterministic validation and human approval where required. The LLM never receives DB credentials and never writes tables.

Policy knowledge is stored/indexed with tenant ID, document classification, version, and access policy. Retrieval always applies tenant/permission filters before semantic ranking. AI conversations, approvals, tool executions, provider metadata, redacted inputs/outputs, evaluation results, and costs become tenant-owned/audited records with retention controls.

## Deployment target

- production WSGI server behind TLS/reverse proxy;
- separate web and worker processes;
- managed MySQL with encrypted backups and tested point-in-time recovery;
- private object storage and managed secrets;
- shared Redis-compatible rate-limit/idempotency/cache store when horizontally scaled;
- environment-specific CORS/CSP and trusted proxy configuration;
- CI gates for lint, unit/integration/API tests, migrations, tenant isolation, SAST/dependency/secret scans, and frontend build.

This architecture intentionally creates reusable tenant, authorization, entitlement, audit, and tool boundaries that a future DigiDARA BusinessOS can share without implementing Finance/CRM/Projects now.
