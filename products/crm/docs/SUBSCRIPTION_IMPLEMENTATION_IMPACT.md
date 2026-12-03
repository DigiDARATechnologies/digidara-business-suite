# CRM subscription implementation impact report

Date: 13 November 2026
Target: `product/crm_latest`
Scope: `products/crm/` only

## Executive summary

The CRM already contains a production billing implementation, but it does not match the approved four-plan specification. It currently uses three legacy plans (`starter`, `pro`, `premium`), a seven-day Premium trial, per-user pricing, purchasable extra seats, Razorpay checkout, and a small set of coarse feature checks. Replacing those assumptions in place would risk tenant lockout, unexpected downgrades, and loss of access to paid historical data.

The implementation will therefore be additive and compatibility-first:

1. Preserve all existing tenant, subscription, payment, usage, and provider records.
2. Introduce a versioned entitlement model and central registry for Starter, Growth, Pro, and Business.
3. Keep existing tenants on legacy-compatible access until an administrator explicitly assigns a new catalogue plan.
4. Apply the 7-day Growth trial and fixed two-account capacity only to new-catalogue subscriptions.
5. Disable new checkout and extra-seat purchase entry points after the informational billing screen is available, while retaining historical payment/webhook data for reconciliation.
6. Enforce every entitlement on the backend; frontend gates are explanatory only.

No destructive schema migration, mass plan rewrite, or automatic user deactivation is permitted.

## Current architecture

### Subscription and billing

- `Tenant` stores `plan_code`, `subscription_status`, `current_period_end`, `billing_exempt`, and `extra_user_count`.
- `CrmPlan` and `CrmSubscription` store the provider-facing plan/subscription state.
- Payment event, payment-page intent, plan-variant, and provider-usage ledgers already exist.
- `services/plan_service.py` is the current central check, but exposes only users, workflows, sources, campaigns, AI scoring, AI follow-ups, AI chat, voice webhooks, and custom roles.
- `routes/billing.py` exposes live Razorpay checkout, upgrade, cancellation, seat purchase, payment claim, and webhook endpoints.
- The frontend already receives subscription state through `AuthContext` and applies coarse route/sidebar checks through `planAccess.js`.

### Current catalogue conflicts

| Concern | Current production behavior | Approved behavior | Impact |
| --- | --- | --- | --- |
| Plans | Basic/Pro/Premium (`starter`/`pro`/`premium`) | Starter/Growth/Pro/Business | Versioned catalogue required; `pro` is semantically ambiguous |
| Trial | 7-day Premium | 7-day Growth | Must change only for new-catalogue tenants |
| Accounts | One base user plus purchasable seats | One primary Admin plus one Employee for every plan | Seat purchase must be retired; pending invitations must reserve capacity |
| Billing | Live Razorpay checkout | Informational only; no live checkout | Preserve provider records, stop new purchase flows |
| Limits | Users/workflows/sources only | Records, storage, fields, forms, workflows, AI credits, campaign contacts, branches | New usage and transaction ledgers required |
| Feature checks | Coarse hard-coded dictionary | Central feature registry and entitlement service | Existing checks must become compatibility aliases |
| Existing tenants | Plan code immediately determines access | Preserve access/data until explicit plan assignment | Requires entitlement version / legacy compatibility state |

## Feature verification matrix

“Implemented” means an end-to-end route and UI are present. “Partial” means the capability exists but lacks the requested plan gate, quota, accounting, or worker revalidation. “Not verified” means the repository does not provide enough evidence to advertise it safely.

| Capability | Status | Evidence / gap |
| --- | --- | --- |
| Lead, customer, task, dashboard CRM | Implemented | Backend routes and frontend pages exist; new combined record quota is missing |
| CSV lead import | Implemented | Import route exists; transactional record quota and assignment validation need enforcement |
| Lead/customer export | Implemented | Export routes exist; plan-specific export gates are missing |
| Reports | Implemented | Reports page and APIs exist; basic/advanced report split is not centralized |
| Workflow automation | Partial | Rules and runs exist; current limits are legacy 0/10/50 and worker revalidation is incomplete |
| Shared communication inbox | Partial | Communication/message history exists; Growth entitlement is not centrally enforced |
| WhatsApp/email campaigns | Partial | Campaign lifecycle and workers exist; monthly unique-contact metering and idempotent reservation are missing |
| AI lead scoring | Partial | Classification routes exist; AI credit charging and complete background-path enforcement are missing |
| AI follow-ups | Partial | Generation, send, scheduler, templates, and analytics exist; Pro gate/credit ledger are missing |
| AI assistant | Partial | Chat, history, conversations, and action logs exist; Pro/Business action distinction and credit accounting are missing |
| Confirmed AI write actions | Partial | Confirmation endpoint and action log exist; Business-only central entitlement is missing |
| Customer 360 | Implemented | `/customers/<id>/360` exists; Pro gate is missing |
| Custom roles | Implemented | Role CRUD and permissions exist; Pro gate currently maps to legacy Premium |
| Branch management | Partial | Employee branch fields/options exist; branch resource model and plan quota are missing |
| Voice AI / call integration | Partial | Connection, call, webhook, and lead-call routes exist; Pro gate and all worker paths need verification |
| Gmail integration | Not verified | OAuth identity infrastructure exists, but a complete tenant Gmail CRM integration was not verified |
| Custom fields/forms | Partial | Lead customization/forms settings exist; count limits are missing |
| Storage | Partial | Customer documents and campaign media exist; aggregate byte accounting and upload reservation are missing |
| Employee invitations | Partial | Invite/resend/accept exist; pending invites do not reserve capacity and cancellation is missing |
| Subscription administration | Partial | Super-admin tenant editing exists; catalogue assignment/history/reactivation workflow is missing |

Missing or not-verified capabilities must not be advertised as available in the plan UI.

## Security and data-isolation findings

- Authenticated tenant context is resolved from the database user record, not from a client claim.
- Connected multi-tenant product ingestion fails closed when `TenantSyncSource` cannot map the source tenant.
- Website database sync is restricted to a configured CRM tenant, but the configuration currently defaults to tenant `1`. The new implementation must require an explicit positive tenant ID in production and must not introduce any new default-tenant fallback.
- Subscription, usage, reservation, and history rows must always include tenant ownership and be queried with tenant scope.
- Worker entry points need the same entitlement and quota service as HTTP routes; a route-only decorator is insufficient.

## Compatibility and migration policy

### Existing tenants

- Existing rows remain untouched during schema deployment.
- Existing plan codes continue through a `legacy_v1` compatibility resolver.
- Existing tenants keep their current features and active users until an explicit new-catalogue assignment.
- A tenant already above a new limit is never automatically truncated or deactivated. Once assigned to the new catalogue, it may read/export retained data but cannot create more of the over-limit resource.
- Legacy `premium` remains readable for historical records; it is not silently renamed because historical `pro` and approved new `pro` have different meanings.

### New-catalogue tenants

- Stable plan codes are `starter`, `growth`, `pro`, and `business`.
- New signup starts a 7-day Growth trial.
- Account capacity is exactly one protected primary Admin and one Employee. A valid pending Employee invitation reserves the Employee slot.
- Plan changes never delete records. Downgrades block new usage and keep existing data readable.
- Expired/suspended workspaces retain authentication and informational/account routes, but mutation is denied centrally until administrator reactivation.

### Billing history

- Provider IDs, payment events, page intents, plan variants, and old subscriptions remain available for audit and reconciliation.
- New-catalogue assignment is administrative/informational. It does not call Razorpay.
- Historical webhook handling may update historical provider rows but must not silently move a tenant onto the new catalogue.

## Additive schema plan

The following structures are added without dropping or renaming existing columns:

- `crm_features`: stable feature registry.
- `crm_plan_features`: plan-to-feature availability.
- `crm_plan_limits`: numeric limits by plan.
- `crm_tenant_usage`: current-period counters and cached resource usage.
- `crm_usage_transactions`: idempotent reservation/commit/release ledger.
- `crm_subscription_history`: immutable administrative lifecycle history.
- Compatibility metadata on the active tenant/subscription to distinguish legacy entitlements from the new catalogue.
- A persistent `is_primary_admin` marker on users, backfilled to one deterministic existing administrator per tenant.

All DDL is safe to re-run. Foreign keys use tenant-safe ownership, and unique idempotency keys prevent double charging.

## Enforcement design

Every protected operation evaluates both:

1. RBAC: may this user perform the action?
2. Entitlement: may this tenant’s current subscription perform the action and consume the resource?

The central service returns structured failures, including:

- `FEATURE_NOT_AVAILABLE`
- `SUBSCRIPTION_READ_ONLY`
- `RESOURCE_LIMIT_REACHED`
- `EMPLOYEE_LIMIT_REACHED`
- `AI_CREDITS_EXHAUSTED`
- `CAMPAIGN_CONTACT_LIMIT_REACHED`

Mutating flows reserve quota in the same database transaction where practical. Asynchronous jobs revalidate immediately before external side effects. Usage commits are idempotent; failed jobs release reservations.

## Delivery phases and verification gates

1. **Analysis and baseline** — this report, feature inventory, legacy conflict map, baseline tests.
2. **Schema and registry** — additive tables/models/migration, four-plan seed, compatibility metadata.
3. **Central backend service** — lifecycle, feature checks, structured errors, legacy adapter, usage ledger.
4. **Account capacity** — protected primary admin, employee/invite reservation, concurrency tests.
5. **Resource and worker enforcement** — records, storage, forms/fields/workflows/branches, campaigns, AI credits.
6. **Frontend context and gates** — central context, locked states, usage indicators, informational billing page.
7. **Admin lifecycle** — assign/change/suspend/reactivate with immutable history; no checkout.
8. **Regression and rollout** — backend tests, worker tests, frontend build/tests, migration rehearsal, rollback notes.

Each phase must pass its focused tests before the next phase is committed. Full regression and frontend build are mandatory before pushing.

## Baseline verification

- Repository scope and branch base verified against the latest `origin/product/crm_latest` commit.
- The existing billing test suite cannot currently start in the available environment because the shared backend virtual environment lacks the declared `plivo` package imported by `lead_call_service.py`. This is a baseline environment issue, not caused by subscription changes.
- No new dependency is required for the entitlement implementation.
- Frontend dependencies and lockfile are present; build verification will be run after frontend changes.

## Principal rollout risks

1. **Ambiguous `pro` code** — resolved by catalogue version, never by a global rename.
2. **Tenant lockout** — prevented by legacy compatibility and explicit assignment.
3. **Double AI/campaign charging** — prevented by tenant-scoped idempotency keys and reserve/commit/release states.
4. **Concurrent invitations** — prevented by locking the tenant capacity row before counting active users and valid pending invitations.
5. **Worker bypass** — prevented by using the same service in HTTP and worker paths.
6. **Historical relationship loss** — employee removal becomes deactivation; primary administrator cannot be removed.
7. **Misleading plan advertising** — plan response exposes only verified implemented features; missing capabilities stay unavailable.

## Final implementation status

The implementation phases described above are complete. The user's final commercial decision overrides the original draft lifecycle text: every new trial is **7 days on Growth**, not 14 days.

### Delivered architecture

- Four centrally defined plans: Starter, Growth, Pro, and Business, with approved monthly/annual minor-unit prices and fixed capacity of one primary Admin plus one Employee.
- Versioned tenant entitlements. Existing tenants remain on `legacy_v1` until an authorized super administrator assigns a catalogue-v2 plan; no existing users or CRM records are changed by the migration.
- Stable feature registry, plan-feature allocation, plan limits, tenant usage counters, idempotent usage transactions, and immutable subscription history.
- Central backend feature checks shared by HTTP requests and workers. Existing RBAC remains mandatory and is evaluated independently from subscription entitlement.
- A protected primary Admin, concurrency-safe Employee capacity, pending-invitation reservation/cancellation, immediate session revocation on deactivation, and preserved historical activity.
- Informational Plan & Usage UI with four-plan comparison and no checkout, seat purchase, add-on, or payment collection controls. Historical provider tables and signed webhooks remain for reconciliation only; all purchase endpoints return `ADMINISTRATIVE_PLAN_ASSIGNMENT_REQUIRED` without provider calls or tenant mutation.
- Authorized and audited plan assignment, upgrade, downgrade, expiry, suspension, exemption, and reactivation through the protected super-admin API.
- Fail-closed website-source tenant mapping. `WEBSITE_CRM_TENANT_ID` must be explicitly set; an absent mapping never falls back to tenant 1.

### Feature and API enforcement summary

| Area | Effective backend enforcement |
| --- | --- |
| Starter CRM | Dashboard, lead/customer/task management, individual communication, basic workflows/reports, employee management, WhatsApp/webhook integrations |
| Growth | Bulk WhatsApp, inbox/history, campaigns, AI scoring/message/summary operations, advanced workflows/reports, Gmail configuration |
| Pro | Customer 360, campaign/audience export, AI assistant/rescoring/follow-ups, custom roles, branches, connected products and Voice AI |
| Business | Confirmed CRM actions, with RBAC, ownership, explicit confirmation, quota checks, audit logging, and no autonomous execution |
| Direct API access | Central request checks plus route-level checks for granular features such as Customer 360, reports, exports, Gmail, inbox, summaries, and confirmed actions |
| Workers | Campaign and AI-follow-up workers revalidate plan access; incompatible queued work is paused or failed without external execution |

Capabilities that could not be verified as operational plan-specific services—such as a dedicated customer success manager, quarterly business reviews, and guaranteed priority/chat support staffing—are not represented as executable entitlements or advertised as delivered product functionality.

### Usage enforcement summary

- Combined lead/customer records: manual creation, conversion, CSV imports, connected integrations, website sync, and confirmed AI actions.
- Storage: customer-document uploads, using the stored byte total. Campaign header media is uploaded directly to Meta and is not retained as CRM storage.
- Custom fields/forms, workflows, and branches: centralized plan limits and create/update validation.
- AI: atomic reserve/commit/release ledger, documented per-operation costs, deterministic idempotency for automatic scoring, and no double charge for internal rescoring inside confirmed actions.
- Campaigns: monthly unique normalized-phone accounting; the first provider attempt consumes usage, while retries in the same UTC month do not charge again.
- Monthly AI/campaign periods reset at the next UTC calendar month. Data is never deleted when a tenant reaches or exceeds a limit.

Structured errors implemented include `SUBSCRIPTION_REQUIRED`, `SUBSCRIPTION_EXPIRED`, `FEATURE_NOT_INCLUDED`, `EMPLOYEE_LIMIT_REACHED`, `RESOURCE_LIMIT_REACHED`, `AI_CREDIT_LIMIT_REACHED`, `CAMPAIGN_LIMIT_REACHED`, and `TENANT_ACCESS_DENIED`.

## Database migration and deployment

Deploy in this order so the application never starts against a missing schema:

1. Back up the CRM MySQL database and record the currently deployed commit.
2. Confirm the target is the CRM service only and set an explicit positive `WEBSITE_CRM_TENANT_ID` if website synchronization is used.
3. Apply `backend/migrations/20261112_subscription_foundation.sql` to the CRM database. The migration is additive and idempotent; it creates the registry/usage/history tables, adds compatibility columns, and marks one deterministic existing administrator per tenant as primary without deactivating anyone.
4. Verify the six new tables and the new tenant/user/plan columns exist. Do not change existing tenant plan codes manually.
5. Deploy the backend and frontend from the same commit. Backend startup idempotently seeds the four-plan catalogue and refuses MySQL startup if required tables are missing.
6. Run `/api/health`, authenticate a legacy tenant, confirm `compatibility_mode: true`, and confirm its existing access remains intact.
7. Create a disposable test tenant and confirm a seven-day Growth trial, one Admin plus one Employee capacity, direct route gates, and informational Plan & Usage rendering.
8. Assign catalogue-v2 plans only through the authorized super-admin console. Monitor application logs, quota errors, worker pauses, and subscription-history rows.

Do not deploy application code before the migration. Do not run `db.create_all()` against production as a substitute for the reviewed SQL migration.

## Rollback

Application rollback is non-destructive:

1. Stop plan assignments and background workers.
2. Redeploy the previously recorded backend/frontend commit.
3. Leave all additive columns and new tables in place. The previous application ignores them, while retaining usage and audit evidence for a later corrected rollout.
4. Do not drop `crm_usage_transactions` or `crm_subscription_history`, and do not rewrite tenant plan codes during rollback.
5. If a tenant was explicitly moved to catalogue v2, use the recorded `crm_subscription_history` entry to review and deliberately restore its prior commercial state; never bulk-rewrite tenants.
6. Re-run health/authentication/tenant-isolation smoke tests and confirm workers are using the restored application version.

The rollback does not require deleting data or reversing the additive DDL. A destructive schema rollback is intentionally not provided.

## Verification results

Executed on 13 November 2026 using isolated SQLite test databases and mocked external providers:

- Full backend regression: **672 tests passed** (`python -W ignore -m unittest discover -s tests -q`).
- Subscription entitlement suite: **14 tests passed**, covering catalogue/prices, seven-day Growth trial, plan boundaries, direct API gates, Customer 360, Gmail, structured expiry, fixed user capacity, primary-admin protection, record limits, AI reserve/release, and campaign idempotency/month boundaries.
- Billing regression: **26 tests passed**, including assertions that retired checkout/seat endpoints return HTTP 410, make no provider calls, and do not mutate tenants.
- Account/employee/tenant-isolation focused regression: **59 tests passed**.
- Python compile check: passed.
- Frontend production build: passed with Vite 8.3.0.
- MySQL 8.0.44 migration rehearsal: passed against an isolated temporary server. The pre-migration shape was simulated, the migration created all six tables and seven columns, and a second application completed idempotently.
- Diff whitespace validation: passed.

No automated test initiated a real message, campaign, AI provider request, payment, or subscription change.

## Production-readiness assessment

The code is ready for a controlled migration-first rollout. The principal operational prerequisites are a verified database backup, explicit website tenant mapping where applicable, backend/frontend deployment from the same commit, and staged catalogue assignment. Legacy tenants remain compatible by design, so rollout does not require a mass commercial migration. Live payment, extra-seat purchasing, and unverified service entitlements remain outside scope.
