# DigiDARA AI Powered CRM — SaaS Readiness Audit

> **2026-09 update:** the tenant-isolation findings below (no tenant concept, zero models
> carry `tenant_id`, admin sees the whole database, etc.) describe CRM **as it stood before**
> a four-phase tenant-isolation rollout landed. That work is now complete: a real `tenants`
> table exists, every tenant-owned model carries `tenant_id`, every query is filtered by it
> (admin included — admin now means "every row in their own tenant," not "every row in the
> database"), the inbound/outbound sync integrations resolve the correct tenant via a
> `tenant_sync_sources` mapping table, and `tests/test_tenant_isolation.py` covers it with a
> dedicated cross-tenant regression suite. See `docs/TENANT_ISOLATION.md` (if present) or the
> tenant-isolation migrations under `backend/migrations/2026091{6,7,8}_*.sql` for specifics.
> The billing/subscription/self-service-signup/multi-tenant-admin-console gaps this document
> describes are still real and unaddressed — only the tenant *data isolation* layer changed.
> The rest of this document is left as originally written, as a snapshot of that earlier
> audit; read the update note above alongside it rather than trusting the "no tenant concept"
> framing below at face value.

Synthesized from `BACKEND_RAW_NOTES.md`, `DATABASE_INVENTORY.md`, `API_INVENTORY.md`, and
`CRM_SCREEN_INVENTORY.md` (full-repo forensic reads — see those files for line-level evidence).
This file answers one question only: **is this a multi-tenant SaaS application today, or a
single-tenant CRM that could later be converted into one?**

**Headline verdict (as of the original audit — see update note above): this is a single-tenant CRM. It is not SaaS in any respect — not
partially, not "SaaS with gaps." There is no tenant concept, no organization entity, no
subscription/billing, no plan enforcement, and no self-service signup anywhere in the
repository.**

---

## A. Multi-Tenancy — NOT FOUND

- Zero models carry `tenant_id`/`organization_id`/`workspace_id`/`account_id`/`company_id`
  (verified by reading all 25 SQLAlchemy models — `DATABASE_INVENTORY.md` lines 9-24).
- The only near-miss is `Integration.agency_id` (`backend/models/integration.py`), a single
  config-selector integer (default `2`, from `CRM_AGENCY_ID` env var) used exclusively to pick
  which stored WhatsApp/Gmail credential row to use. It never appears on `leads`, `customers`,
  `users`, `tasks`, `campaigns`, or any business-data table, and is not read per-request from
  any auth/session context — it's a static config value, not tenant resolution.
- `CompanySettings` is a MySQL singleton (`CHECK (id = 1)`) — one company's settings, not one
  row per tenant.
- **Cross-tenant data leakage risk: not applicable** — there is only one tenant. If this schema
  were used to host multiple customers today (e.g., by running separate app instances per
  customer against separate databases), that would work operationally, but nothing in the
  *application* enforces or even represents tenant boundaries — a single deployment cannot
  safely serve two businesses.

## B. User Management — Real, but no self-service

| Capability | Status | Evidence |
|---|---|---|
| Signup (self-service) | **NOT FOUND** | No `POST /api/auth/signup` or equivalent; accounts are created only via `POST /api/employees/` by an already-authenticated admin/permitted staff (`backend/routes/employees.py::create_employee`) |
| Login | IMPLEMENTED | `POST /api/auth/login` + mandatory WhatsApp-OTP 2FA (`routes/auth.py`) |
| Logout | STUB | No-op, stateless JWT, no revocation (`API_INVENTORY.md` auth section) |
| Password reset (self-service "forgot password") | **NOT FOUND** | No such endpoint exists; only authenticated `change-password` requiring the current password |
| Admin-resets-another-user's-password | **NOT FOUND** | `PUT /api/employees/<id>` does not accept a `password` field |
| Email verification | **NOT FOUND** | No verification-token flow anywhere |
| OAuth (Google/Microsoft login) | **NOT FOUND** | No OAuth client library, no `/oauth` routes |
| Invitations (invite-by-email) | **NOT FOUND** | New employees are created directly with a password by an admin; there is no email-invite/accept-invite flow — a dismissible "Login ID created" banner is the only handoff mechanism, credentials are relayed manually |
| Roles/permissions | **IMPLEMENTED, real** | Two-layer RBAC: page/action permission (`permissions.py` + `RolePermission` table) and row-level scoping (`scoped()` helpers) — see `BACKEND_RAW_NOTES.md` §1. Custom roles are creatable. |
| User deactivation | IMPLEMENTED | `is_active` flag, `PUT /api/employees/<id>` |
| User deletion | IMPLEMENTED (hard delete) | `DELETE /api/employees/<id>` with 15-table referential cleanup (`delete_employee_records()`) |

## C. Organization Management — NOT FOUND

No organization-creation flow, no organization-switching UI, no workspace concept. `Settings.jsx`
has a "Company Profile" card (name/tagline/website/email/phone/city/GST number) but this edits the
**one** `CompanySettings` singleton row — it is company profile data for the single business
running the CRM, not a create/manage-multiple-organizations feature. No logo upload, no
per-org branding beyond text fields, no timezone/currency/locale settings found. No ownership
transfer, no organization deletion (there is only ever one).

## D. Subscription Management — NOT FOUND

No plan/tier concept anywhere: no `Subscription`/`Plan` model, no pricing data, no free/trial/paid
distinction, no upgrade/downgrade/cancel endpoints. Confirmed by a repo-wide case-insensitive
grep for `subscription|stripe|razorpay|paddle|billing|pricing|checkout|\bplan\b|upgrade` across
both `backend/` and `frontend/src/` — **zero matches** outside this audit's own output files.

## E. Billing — NOT FOUND

No payment provider SDK in `backend/requirements.txt` or `frontend/package.json`. No checkout
flow, no invoice/receipt generation, no payment history, no tax/GST *billing* logic (the
`gst_number` field on `CompanySettings` is the business's own tax ID for their profile, not a
billing/invoicing subsystem), no coupons, no refunds, no payment webhooks, no customer billing
portal.

## F. Usage Limits — NOT FOUND (as a plan-enforcement concept)

The only numeric caps in the system are **fixed, global, operational** limits unrelated to any
subscription tier:
- `AI_CHAT_MAX_CONVERSATIONS` (30) / `AI_CHAT_MAX_MESSAGES_PER_CONVERSATION` (50) — chat history
  retention/pruning, not a monetized quota.
- `communication/bulk-whatsapp` caps at 200 recipients per call — an operational batch-size
  limit, not a plan feature.
- `LOGIN_OTP_MAX_ATTEMPTS` (5) — anti-brute-force, not usage metering.

None of these are tied to a plan, none are configurable per customer, and there is no usage
*tracking* (no counters for messages sent/AI tokens used/contacts stored that could ever feed a
billing or gating decision).

## G. Feature Gating — NOT FOUND (as a plan concept)

Feature access is controlled entirely by the RBAC system (role → page → action), which is a
**permissions** model, not a **plan-entitlement** model. Every feature (AI chat, campaigns,
automation, WhatsApp, reports) is available to any role an admin chooses to grant it to — there
is no code path anywhere that checks "does this organization's subscription include this
feature."

## H. SaaS Authorization Chain

Tracing the requested chain (Rule 6 of the audit brief):

```
Signup → User → Organization/Tenant → Subscription → Plan → Feature entitlement →
API authorization → Tenant-scoped DB query → Usage tracking → Billing
```

| Link | Status |
|---|---|
| Signup | **BREAK** — no self-service signup exists |
| User | present (admin-provisioned) |
| Organization/Tenant | **BREAK** — no entity exists |
| Subscription | **BREAK** — no entity exists |
| Plan | **BREAK** — no entity exists |
| Feature entitlement | **BREAK** — RBAC exists but is not plan-derived |
| API authorization | present and well-implemented (JWT + permission decorator, consistently applied — see `API_INVENTORY.md`) |
| Tenant-scoped DB query | **N/A** — nothing to scope by, since there is one tenant |
| Usage tracking | **BREAK** — not found |
| Billing | **BREAK** — not found |

**The chain breaks at the very first SaaS-specific link (no signup → no tenant) and never
recovers.** What exists downstream (API authorization, RBAC) is real and solid, but it is
single-tenant-application authorization, not SaaS tenant/plan authorization.

## I. Tenant Data Isolation — Not applicable (no tenants to isolate)

Every business-data query (`leads`, `customers`, `tasks`, `campaigns`, etc.) is unscoped by
tenant because there is no tenant column to scope by. Row-level `scoped()` filtering exists and
is real, but it scopes by **user ownership** (`assigned_to == current_user`) for non-admin
roles, not by organization. An admin role sees all data in the single company database — which
is correct single-tenant behavior, but would be a severe cross-tenant leak if this codebase were
naively pointed at a shared database for multiple customers without adding tenant columns and
rewriting every `scoped()`/`scoped_query()` helper and every raw query in
`reports.py`/`search.py`/`ai_copilot.py` (12+ tool functions) to filter by tenant.

## J. SaaS Onboarding — NOT FOUND

No onboarding wizard, no industry-selection step, no CRM/pipeline setup wizard, no integrations
setup wizard, no AI setup step, no plan-selection step, no trial activation. `Login.jsx` is a
bare login form; there is no post-login "first run" experience anywhere in `App.jsx`'s routes.

## K. SaaS Admin Panel — NOT FOUND (as a platform-operator surface)

A conventional **admin role** exists within the single tenant (role/permission management,
employee management) — this is ordinary RBAC, not a platform-operator "super admin" panel. There
is no tenant list, no tenant suspension/deletion, no cross-tenant usage monitoring, no
platform-level feature-flag system, no impersonation, no cross-tenant support tooling.

*Separately*, `bot_updated.py` (the standalone WhatsApp bot, see `INTEGRATION_INVENTORY.md`)
ships its own weakly-protected `/admin`, `/admin1`, `/whatsappaichatbot` routes — these are
operational debugging pages for the bot's own chat data, unrelated to CRM tenancy, and are a
**security concern** (see `SECURITY_AUDIT.md`), not a SaaS admin capability.

## L. SaaS Infrastructure — Confirmed absent across the board

| Item | Status | Evidence |
|---|---|---|
| Docker / docker-compose | **NOT FOUND** | No `Dockerfile`/`docker-compose.yml` anywhere in the repo |
| CI/CD | **NOT FOUND** | No `.github/workflows`, no `.yml` pipeline files anywhere |
| Background job queue (Celery/RQ) | **NOT FOUND** | No such dependency; only one test-mode-only `threading.Thread` scheduler (AI follow-ups) and ad-hoc threads in `bot_updated.py` |
| Caching (Redis) | **NOT FOUND** | No cache dependency or layer |
| Rate limiting / API throttling | **NOT FOUND** | No `flask-limiter`; login/OTP endpoints are unthrottled beyond OTP-specific attempt counters |
| Monitoring / error tracking (Sentry, etc.) | **NOT FOUND** | Local `try/except` + stdout logging only |
| Object storage (S3, etc.) | **NOT FOUND** | Files (customer documents) are stored as base64 directly in MySQL `LONGTEXT`, no object storage |
| Health checks | Not confirmed present | Not identified in either agent's read of `app.py` |
| Backups | **NOT FOUND** | No backup scripts/config in repo (infra-level, may exist outside repo — cannot confirm either way) |
| Secrets management | Weak | `SECRET_KEY`/`JWT_SECRET_KEY` fall back to hardcoded `"dev-secret"`/`"dev-jwt-secret"` if env vars unset (`config.py:25-26`) |

---

## SaaS Readiness Score: 4 / 100

**Methodology:** 24 weighted areas per the audit brief (multi-tenancy, tenant isolation, auth,
authorization, user mgmt, org mgmt, subscription mgmt, billing, payment integration, plan
enforcement, feature gating, usage limits, trial, onboarding, admin panel, webhooks, background
jobs, storage, monitoring, logging, security, deployment, backups, scalability), each scored
0 (absent), 0.5 (partial/adjacent), or 1 (present), then normalized to 100.

Points awarded:
- **Authentication** (1.0) — real JWT + OTP 2FA, well-implemented.
- **Authorization / RBAC** (1.0) — real, consistently applied two-layer permission system.
- **User management** (0.5) — real CRUD/roles, but no self-service signup/invite/password-reset.
- **Webhooks** (0.5) — one real, well-implemented HMAC-signed inbound webhook (lead ingestion),
  but no billing/subscription webhooks (none exist to have).
- **Logging** (0.3) — present (Python logging/`ActivityLog` table) but no external aggregation.

Everything else (multi-tenancy, tenant isolation, org management, subscription management,
billing, payment integration, plan enforcement, usage limits, trial, onboarding, admin/tenant
panel, background jobs, object storage, monitoring, deployment/Docker/CI, backups, scalability)
scores 0. Weighted sum ≈ **4/100**.

---

## STEP 26 — Production Readiness Level

**Level 2 — Functional application.**

Evidence for *not* Level 3 (production-ready single-tenant CRM): no rate limiting, hardcoded
dev secret-key fallback, no Docker/CI, no monitoring, unencrypted secrets at rest, no
password-recovery flow, fabricated campaign-engagement metrics. Evidence it clears Level 1
(prototype): the core CRM (leads/customers/tasks/reports/RBAC/WhatsApp/email/workflows-for-lead-
status) is genuinely functional end-to-end against a real database with real external
integrations, not mocked — this is a working internal tool, just not hardened or multi-tenant.

**Not Level 4 or 5** — no multi-tenancy exists at all, which is the defining requirement for both.

---

## STEP 46 — Final SaaS Question

> **Can multiple independent businesses subscribe to this application and safely use it as
> separate CRM tenants without seeing or modifying each other's data?**

# NO

There is no mechanism by which a second business could even create an account in a running
instance of this application (no signup), let alone have its data isolated from the first
business (no tenant column on any model, no tenant-scoped query anywhere in the codebase). A
single deployment of this application, as written, serves exactly one business. Serving a second
business today would require standing up a second, fully separate deployment (own database, own
`.env`, own domain) — which is multi-*instance*, not multi-*tenant* — and even then, the
application itself would need `INTEGRATION_ALLOWED_SOURCES`-style shared secrets and the
`CRM_AGENCY_ID` config value reconfigured per instance manually.
