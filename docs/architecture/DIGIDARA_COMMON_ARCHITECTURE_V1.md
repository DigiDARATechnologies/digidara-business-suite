# DigiDARA Common Architecture — Version 1 Baseline

**Date:** 2026-09-05
**Status:** Consolidated from the product-level Common Architecture alignment reports for CRM, People, and Voice AI, cross-checked against `docs/architecture/digidara-common-architecture.md` and the repository's shared documentation.

## 0. Document Purpose

This document is the **Version 1 Common Architecture baseline** for DigiDARA Business Suite.

It defines the architecture rules that CRM, People, Voice AI, and future DigiDARA products must follow so that they remain independently usable and independently deployable **while being compatible** with future Business Suite Integration and a future Common SaaS Platform.

**This Common Architecture applies equally to every DigiDARA product — CRM, People, Voice AI, Finance, WhatsApp Automation, Instagram Automation, Messenger Automation, and Web Chatbot — without exception.** No product operates under a separate or parallel architecture. Voice AI, People, and CRM are all full members of the same Common Architecture; they simply differ in how far each has progressed toward compliance with it (see §14).

**Common Architecture is a compatibility/standards layer. It is not the Common SaaS implementation.**

Nowhere in this document should the reader conclude that centralized identity, centralized billing, subscriptions, entitlements, an event bus, AI Manager, or Business Suite Integration already exist as *shared, cross-product* services. They do not. Where a product has already built a real, product-level implementation aligned with one of these future directions — Voice AI's organization/tenant model, RBAC, billing, entitlements, usage/quota enforcement, and provider-credential security; People's tenant/membership/audit foundation — this document treats each as a **current product implementation that complies with the Common Architecture's direction**, and a candidate reference pattern for the eventual shared platform. Neither is the Common SaaS Platform itself, and neither is evidence that the Common SaaS Platform already exists.

---

## 1. Business Suite Product Model

DigiDARA Business Suite consists of standalone products. At minimum, the product set is:

- CRM
- People
- Finance
- Voice AI
- WhatsApp Automation
- Instagram Automation
- Messenger Automation
- Web Chatbot

**Agreed rules, confirmed consistent across all three product alignment reports and the shared architecture document:**

- **CRM is NOT the parent product.** No document, in any product or at the repository root, describes CRM as parent, primary, or core relative to the other seven.
- **Products remain independently usable.** Each of the three implemented products (CRM, People, Voice AI) runs, builds, tests, and deploys entirely on its own — confirmed by each product's own CI pipeline and Docker setup.
- **Products remain independently deployable.** Three separate CI workflows (`crm-ci.yml`, `people-ci.yml`, `voice-ai-ci.yml`), three separate Docker Compose setups, no shared deployment artifact.
- **Business Suite integration is additive.** Nothing about a product's current independent operation is expected to change when integration is added later.
- **No product may directly access another product's internal database.** Verified true today: a repo-wide search across all three implemented products found zero references to any other Business Suite product's code or database, in any of them.

Five of the eight products (Finance, WhatsApp Automation, Instagram Automation, Messenger Automation, Web Chatbot) have no code yet — this baseline's rules for them (§18) are architectural expectations for when they arrive, not descriptions of an existing implementation.

---

## 2. Product Boundary Rules

Drawn directly from the three product-level alignment reports (`products/crm/docs/COMMON_ARCHITECTURE_ALIGNMENT.md`, `products/people/docs/COMMON_ARCHITECTURE_ALIGNMENT.md`, `products/voice-ai/docs/COMMON_ARCHITECTURE_ALIGNMENT.md`). Nothing below is invented beyond what those reports state.

### CRM

**Owns:** leads, customers, tasks, campaigns, workflow automation, reporting, CRM-scoped AI (read-only chat, lead scoring, follow-up generation), communication history, CRM settings, CRM's own external integrations (WhatsApp, Gmail, Google Places, Groq), employee/role/permission management for CRM's own RBAC, and the bundled WhatsApp bot process (part of CRM's own footprint, not a separate product).

**Does not own:** cross-product user identity, organization/tenant definition, billing/plans/subscriptions/entitlements, any other product's data, AI Manager or cross-product orchestration.

### People

**People is a product-specific implementation within the same Common Architecture as CRM and Voice AI** — not a separate architecture. Its tenant/membership/audit foundation is a current product implementation that complies with the Common Architecture's direction (§5, §17), not the Common SaaS Platform itself.

**Owns:** employees, attendance, leave, payroll, HR documents, performance/activity tracking, HikCentral integration, WhatsApp attendance reports, the AI HR assistant (read-only, disabled-by-default SQL generation), and its own real tenant/membership/audit foundation (`tenants`, `tenant_memberships`, `audit_events`).

**Does not own:** cross-product identity, billing/subscriptions (none exist in People's code), any other product's data. The legacy Express `server/` component is present but confirmed dead — not part of People's active product boundary (see §14 for detail carried from the People report).

### Voice AI

**Voice AI is a product-specific implementation within the same Common Architecture as CRM and People** — not a separate architecture. Its organization/tenant model, RBAC, billing, entitlements, usage/quota enforcement, and provider-credential security are **current product implementations that comply with the Common Architecture's direction** (§5, §17) — they are not the Common SaaS Platform itself, and they do not exempt Voice AI from any rule in this document.

**Owns:** campaigns, calls, call logs, call events, call outcomes, lead qualifications, customer records, voice AI configuration (conversation policy, TTS, greeting behavior), telephony/Plivo provisioning, voice-specific knowledge base, call/realtime usage tracking, its own RBAC (admin/agent), audit log, and its own real, working billing/subscription/entitlement system (Razorpay-integrated) — the most complete current implementation of the SaaS-adjacent capabilities described in §17 among the three implemented products.

**Does not own:** cross-product identity, organization/tenant definition as a *shared* concept (Voice AI's `organizations` table is real but scoped to Voice AI only today), any other product's data, platform-level administration.

### Future products (Finance, WhatsApp Automation, Instagram Automation, Messenger Automation, Web Chatbot)

Only the architectural rule is defined here, not functionality (see §18 for the full rule set): each will own its own business data, its own product-specific configuration, and its own product-specific RBAC, following the same boundary pattern as the three implemented products.

---

## 3. Data Ownership

**Principle:** each product owns its own business data. No shared business-data table exists, or is proposed, across products today.

| Product | Representative owned data (not exhaustive — see the product's own alignment report for the full table) |
|---|---|
| CRM | leads, customers, CRM workflows, campaigns, CRM tasks, CRM-specific configuration (`company_settings`, `integrations`) |
| People | employees, attendance, leave, payroll, HR documents, HR-specific configuration (`company_profile`, leave/attendance policy) |
| Voice AI | campaigns, calls, call logs, call outcomes, voice-specific configuration, voice knowledge (`knowledge_documents`), voice usage (`realtime_usage`) |

These lists are illustrative, matching each product's own alignment report — they are **not claimed to be exhaustive** beyond what those reports document.

---

## 4. Database Boundary

**Rules, binding on all products:**

- No product directly reads another product's internal database.
- No product directly writes another product's internal database.
- Shared business context must move through supported interfaces: REST APIs, documented APIs, events, or webhooks — never a direct database connection to another product's schema.
- Product databases remain product-owned; there is no shared/central database today, and none is proposed by this document.

**Why this matters:** direct cross-product database access is the single fastest way to destroy independent deployability — a schema change in one product would silently break another. All three implemented products were independently verified (via repo-wide search) to have **zero** violations of this rule today. CRM's two external MySQL connections (to its own bundled WhatsApp bot's database, and to an external marketing website's database) are explicitly **not** violations of this rule — neither target is a Business Suite product; both are documented in CRM's own alignment report as internal-to-CRM or external-to-the-Suite integrations, not cross-product database access.

---

## 5. Identity / Organization / Tenant Direction

This is the most consequential unresolved area in the current baseline, and this document does not force a resolution the source material hasn't already reached.

**Current reality, factually stated:**

- **CRM**: no tenant/organization implementation of any kind. Single company per deployment, confirmed by its own alignment report.
- **People**: has a real, working tenant foundation — `tenants`, `tenant_memberships` (a join table supporting a user belonging to multiple tenants), `tenant_id` on 13+ business tables, server-resolved tenant context via Flask's `g`. Uses the word **"tenant"** exclusively in schema and code.
- **Voice AI**: has a real, working organization-based multi-tenancy foundation — `organizations` as the FK root for nearly every business table, `organization_id`, tested tenant isolation (a historical migration tightened a previously-global-unique index to per-organization), organization-scoped encrypted provider credentials. Uses the word **"organization"** exclusively in schema and code. Its membership model is simpler than People's — one organization per user, no separate membership table.

**What this document does NOT do:** it does not declare "tenant" and "organization" to be formally the same concept, and it does not pick one product's terminology as canonical. People's own alignment report offers an assessment that its "tenant" is *likely* equivalent to whatever a future Business Suite "organization" would mean — but explicitly flags this as **a required decision, not a settled fact** (see §16 of that report). This baseline preserves that position rather than overriding it.

**What this document does state, as binding principle:**

- A canonical identity/organization/tenant model is required before centralized Common SaaS implementation — it does not exist yet.
- Product-specific tenant/organization implementations (People's and Voice AI's) **must not independently expand into separate SaaS platforms without coordination.** Both were built before this coordination requirement existed in an actionable form (see the timeline note in People's own alignment report — its tenant design predates the common architecture document's mature version by roughly a day; Voice AI's predates the entire Business Suite repository by about a month). This is not a criticism of either product team — it is the reason a reconciliation decision is now needed before either implementation grows further.
- The final canonical model — including whether it is called "tenant," "organization," or something else, and whether it adopts People's multi-membership model, Voice AI's single-membership model, or a new design — **must be approved before centralized Common SaaS implementation begins.** This is an explicitly unresolved decision (see §16 below).

---

## 6. Authentication Boundary

**COMMON PLATFORM (future responsibility, not implemented today):**
- Shared identity across products
- Organization/tenant membership resolution shared across products
- A common authentication lifecycle (token issuance, rotation, revocation) shared across products

**PRODUCT RESPONSIBILITY (today, correctly so):**
- Product-specific authentication compatibility (each product issues and validates its own tokens)
- Product-specific session/security requirements
- Product-level authorization on top of whatever identity resolves

**Current implementations, factually stated — none are centralized:**

| Product | Current authentication |
|---|---|
| CRM | JWT access (15 min) + refresh (30 min), mandatory WhatsApp-OTP second factor (unless disabled per-user), admin-provisioned accounts only, no self-service signup |
| People | JWT access (1h) + DB-persisted refresh (7d, plaintext, non-rotating — a confirmed unfixed gap), bcrypt password hashing, self-service signup exists but is hardcoded to one legacy tenant slug (not general multi-tenant onboarding), admin-provisioned employee accounts require activation |
| Voice AI | Custom HMAC-signed token, PBKDF2-SHA256 password hashing (310,000 iterations), Google Sign-In supported, **genuine self-service organization signup** (`POST /auth/workspaces`) — the most mature onboarding among the three, account lockout and IP-based rate limiting on auth endpoints |

**None of these three implementations are centralized, and none should be read as a preview of what centralized authentication will look like** — each is a product-local solution to a product-local problem. Voice AI's token-to-DB re-validation pattern (never trusting a stale JWT claim) is flagged in its own alignment report as a strong candidate pattern for a future shared identity service — see §19.

---

## 7. Authorization / RBAC

**COMMON PLATFORM (future):** platform-level access, organization/tenant membership, "does this organization have product X enabled" (product access — see §9).

**PRODUCT (today):** product-specific permissions.

| Product | Product-specific RBAC (factual, from each alignment report) |
|---|---|
| CRM | Page/action permission matrix (15 pages × actions: leads, campaigns, workflows, reports, etc.) plus row-level `scoped()` filtering — two independently-applied layers |
| People | Four roles (`PLATFORM_SUPER_ADMIN`, `COMPANY_ADMIN`, `HR_ADMIN`, `EMPLOYEE`) with an explicit permission-string catalog (`employee.*`, `payroll.*`, `leave.*`, `documents.*`) |
| Voice AI | Two roles (`admin`, `agent`), enforced via router-level and parameter-level FastAPI dependency injection |

No product's RBAC model is claimed to be, or should be assumed to become, the common platform's RBAC shape. Each is legitimately product-specific per the principle in §9.

---

## 8. Product Access vs. Product Permissions

This distinction is a **mandatory architecture principle**, not an implementation detail:

- **Common SaaS question (future):** *"Does this organization/tenant have access to CRM at all?"* — a platform-level, product-access question. Does not exist today.
- **Product question (today, per-product):** *"What can this specific user do inside CRM?"* — CRM's own permission matrix, People's own role catalog, Voice AI's own admin/agent split.

These two questions must remain architecturally separate. A future common platform answering the first question must not need to understand or duplicate any product's internal permission model to do so, and no product's internal permission model should attempt to answer the first question itself.

---

## 9. Configuration Ownership

Three categories, applied consistently across all three alignment reports:

**A. Common/platform configuration (future, not implemented):** none exists today. If a shared identity/tenant service is built, its signing keys and tenant-resolution configuration would live here.

**B. Product configuration (today, per-product):** `SECRET_KEY`/`JWT_SECRET_KEY` (CRM), `JWT_SECRET` (People), `JWT_SECRET` (Voice AI) — each product's own; CRM's `PERMISSION_PAGES`, People's `ROLE_PERMISSIONS`, Voice AI's `role_code` values; each product's own database connection settings.

**C. Tenant/provider-specific product configuration (today, per-product, real):** CRM's `integrations` table (WhatsApp/Gmail credentials, keyed by a static `agency_id` config selector — explicitly **not** a tenant column, per CRM's own report); People's HikCentral/mail/WhatsApp provider settings; Voice AI's `tenant_credentials_service.py` (real, Fernet-encrypted, per-organization Plivo/OpenAI credentials with shared-default fallback).

**No product assumes it owns future common-platform configuration.** Each alignment report explicitly documents its product configuration as product-local, not as a claim on what a shared platform will eventually own.

---

## 10. API Boundaries

**Standard:** each product must expose its business capabilities through documented interfaces where cross-product integration is required. No product is required to expose everything internally — only what integration needs.

**Current readiness (factual, no fake APIs):**

| Product | Current API status |
|---|---|
| CRM | Internal-only REST API (JWT-protected). One endpoint (`POST /api/integrations/leads`) already has the right shape for a future integration contract — signed requests, idempotent retries, source-system attribution — but is not currently used cross-product. |
| People | Internal-only REST API (JWT + tenant-membership gated). No formal external contract exists. |
| Voice AI | Internal-only REST API (JWT-gated, router-level and parameter-level dependency injection). No formal external contract exists. |

**All three are "API foundation only."** None currently exposes a cross-product integration API. Future integration expectation: each product's candidate future-facing endpoints are documented in its own alignment report's API Boundary section (e.g., CRM's lead creation/update, People's employee/attendance/leave, Voice AI's campaign/call/lead-qualification) — none of these are built as cross-product contracts today.

---

## 11. Event Boundaries

**Standard:** future business events must carry, at minimum:

- `event_id` — unique identifier for deduplication
- `event_type` — the event name (e.g., `LeadCreated`)
- `version` — schema version of the payload, to allow evolution without breaking consumers
- `timestamp` — when the event occurred
- Tenant/organization context — every event must be attributable to a tenant/organization once that concept is canonical (§5)
- `producer` — which product emitted the event
- `payload` — the event-specific data
- Idempotency handling — consumers must be able to safely process the same event twice
- Retry handling — producers/consumers must tolerate delivery failures
- Security — events must not leak sensitive data (e.g., an activation token, a payment amount) beyond what a consumer legitimately needs

**Potential event examples, already identified by the shared architecture document and echoed independently by more than one product's alignment report:**

`LeadCreated`, `LeadQualified`, `CustomerCreated`, `CampaignStarted`, `CampaignCompleted`, `MessageReceived`, `PaymentCompleted` (from `digidara-common-architecture.md`), plus product-specific additions each alignment report proposes: CRM's `TaskCreated`/`TaskCompleted`; People's `EmployeeCreated`/`EmployeeActivated`/`LeaveApproved`/`PayrollProcessed`/`AttendanceRecorded`/`EmployeeOffboarded`; Voice AI's `CallStarted`/`CallCompleted`/`CallFailed`.

**These are architectural event concepts. No event bus exists. No cross-product event flow is implemented anywhere in the Business Suite today.** Each product's alignment report is explicit that these tables document *where in the current code* such an event would originate, not a working pipeline.

---

## 12. Webhook Rules

**Standard, drawn from actual product findings:**

- **Inbound webhook validation**: where a provider supports request signing, it must be verified. CRM's inbound lead-intake webhook does this correctly (HMAC-SHA256). Voice AI's Razorpay billing webhook does this correctly (HMAC-SHA256, idempotent via a unique event-ID constraint). Voice AI's Plivo *compliance*-application webhook does **not** currently validate a signature — a self-documented, narrow-blast-radius gap in Voice AI's own code (cannot place calls, access data, or bypass provider approval; at worst flips an internal tracking-table status).
- **Authentication/signature verification where the provider supports it**: the standard, not yet universally met (see above).
- **Tenant context**: any future cross-product webhook must be attributable to a tenant/organization once §5's canonical model exists.
- **Replay protection where appropriate**: CRM's lead webhook uses a clock-skew window; Voice AI's billing webhook uses a unique event-ID constraint for idempotency. Neither product's *inbound provider* webhooks (e.g., Voice AI's Plivo call-status callbacks) currently need this in the same way, since they aren't cross-product.
- **Audit requirements**: webhook-triggered mutations should be logged (Voice AI's `audit_logs`, People's `audit_events`, CRM's `activity_log` — all real, all product-local today).
- **Error handling**: a failed webhook must not silently corrupt state — not separately re-verified across all three products in this consolidation pass; each product's own alignment report is the source of truth for its own webhook error handling.

---

## 13. Business Suite Integration Readiness

**Explicit statement, binding on how this section is read:** no cross-product integration is considered complete merely because architecture documents exist. Everything below reflects code-verified readiness or the confirmed absence of it.

| Product | Integration readiness | APIs available (cross-product) | Events available (cross-product) | Gaps |
|---|---|---|---|---|
| CRM | 🔵 Foundation only | None built as a cross-product contract; `/api/integrations/leads` has the right shape but isn't used cross-product | None implemented | No tenant/organization context to attach to any future event; no other product currently sends CRM anything |
| People | 🔵 Foundation only | None built as a cross-product contract | None implemented | Same — no tenant/organization context resolved cross-product; no other product currently consumes People data |
| Voice AI | 🔵 Foundation only, structurally the most ready (clean internal API boundary, consistent authorization) | None built as a cross-product contract | None implemented | Not blocked internally — the gap is that no other product currently has code ready to consume anything from Voice AI |

**No cross-product integration code exists anywhere in the Business Suite today**, confirmed independently in each product's alignment report via repo-wide search. This is the accurate, current state — not a criticism of any product, since Business Suite Integration is the *next* roadmap stage, not this one.

---

## 14. Product-Specific Common Architecture Summary

### CRM

1. **What already complies:** a single `current_user()` chokepoint every route passes through; a single `permission_required` decorator pattern; zero cross-Business-Suite-product database access; externalized configuration; no hardcoded secrets (`SECRET_KEY`/`JWT_SECRET_KEY` fail closed if unset).
2. **What was stabilized:** a stale documentation claim ("no automated test suite yet" — false, 79 tests exist and pass) was corrected in `docs/ARCHITECTURE.md`. No application code required a change.
3. **What remains product-specific:** leads, customers, tasks, campaigns, workflows, reporting, CRM's read-only AI features, the bundled WhatsApp bot.
4. **What is deferred:** tenant/organization schema, centralized identity integration, centralized permission integration, formal integration API layer.
5. **What must happen before Business Suite Integration:** at least one other product ready to exchange data with CRM (none yet); a decided common platform shape for tenant/identity to integrate CRM's documented insertion points against.
6. **What belongs to future Common SaaS:** the entire tenant/organization/identity/entitlement layer — CRM has none of it today and none was added.

### People

*People, like CRM and Voice AI, is a product-specific implementation within the same Common Architecture.*

1. **What already complies:** real, applied tenant migration (`tenant_id` on 13+ tables, backfilled, `NOT NULL`); server-resolved tenant context that never trusts a client-supplied header; a centralized permission engine (`authorization.py`); confirmed-dead legacy Express server posing no active risk.
2. **What was stabilized:** two confirmed, currently-exploitable cross-tenant vulnerabilities were fixed (`settings.py::update_admin_password` had no authorization decorator and no tenant scoping; `auth.py::update_credentials`/`delete_credentials` had no tenant filter at all) — both closed with a tenant-membership check, both covered by new regression tests. A runtime bug (missing `tenant_id` argument on the WhatsApp attendance-report routes) and a disabled authorization decorator on the HikCentral sync trigger were also fixed.
3. **What remains product-specific:** employee/attendance/leave/payroll/document/resignation logic and schema; the `ROLE_PERMISSIONS` catalog; HikCentral and WhatsApp attendance integrations.
4. **What is deferred:** plaintext/non-rotating refresh tokens; unrate-limited password-reset OTP verification; public unauthenticated profile-picture serving; consolidating duplicate `employee_credentials`/`users` tables; consolidating the dual payroll domain; formal retirement of the legacy Express server.
5. **What must happen before Business Suite Integration:** same as CRM — another product ready to integrate, and a decided common platform shape.
6. **What belongs to future Common SaaS:** People's tenant/membership foundation is a genuine reference-design candidate (see §19) — but centralized identity, billing, and platform administration remain unbuilt, correctly.

### Voice AI

*Voice AI, like CRM and People, is a product-specific implementation within the same Common Architecture — its current SaaS-adjacent capabilities (organization/tenant model, RBAC, billing, entitlements, usage/quota, credentials/security) comply with this Common Architecture's direction; they are not the Common SaaS Platform itself.*

1. **What already complies:** real, migration-hardened organization-based tenant isolation (a historical migration tightened a global-unique index to per-organization); router-level and parameter-level authorization consistently applied across all 17 API routers (independently re-verified route-by-route in this consolidation's source material, finding no gap); a real, working, Razorpay-integrated billing/entitlement system; genuine self-service organization onboarding.
2. **What was stabilized:** nothing required a code change — an independent re-verification of every router's authorization pattern found no gap analogous to People's, so no fix was made, correctly, per the instruction not to alter working functionality without a finding.
3. **What remains product-specific:** campaigns, calls, telephony configuration, voice knowledge base, the two-role (admin/agent) RBAC model, Voice AI's specific call-based billing/quota semantics.
4. **What is deferred:** signup CAPTCHA/email verification, frontend dependency upgrades, and the self-documented Plivo compliance-webhook signature gap — all correctly classified as deferrable, not urgent.
5. **What must happen before Business Suite Integration:** Voice AI itself is ready to expose its APIs; the gap is entirely that no other product currently consumes anything from it.
6. **What belongs to future Common SaaS:** Voice AI's tenant-isolation, encrypted-credential, and authorization-enforcement *patterns* are strong reference candidates (§19); its billing/entitlement *code* needs generalization beyond calls-as-the-unit before any shared reuse; its single-organization-per-user membership model is simpler than People's and would need extension for multi-organization membership if a common platform requires it.

---

## 15. Architectural Rules for Future Products

When Finance, WhatsApp Automation, Instagram Automation, Messenger Automation, and Web Chatbot are introduced, each **must**:

- Remain independently deployable (own CI, own Docker, own deployment path).
- Own its own business data — no shared business-data table with any other product.
- Not access another product's database directly, under any circumstance.
- Expose documented APIs where cross-product integration is actually required — not speculatively, in advance of a real integration need.
- Publish/consume clearly defined events where integration requires it, following the event shape in §11 once a canonical tenant/organization model exists.
- Accept future tenant/organization context through a single, well-defined chokepoint (following the pattern all three implemented products already use: CRM's `current_user()`, People's `middleware/auth.py`, Voice AI's `current_admin`/`current_user` dependencies) — so that a future common platform's identity/tenant resolution can be injected without a rewrite.
- Separate platform access ("is this product enabled for this org") from product permissions ("what can this user do in this product"), per §8.
- Avoid creating an independent billing/SaaS platform. If a new product genuinely needs billing before a common platform exists, it should be built with the awareness that **two products (People, Voice AI) have already built independent SaaS-adjacent systems without coordinating with each other** — a third one would make eventual consolidation strictly harder, not easier. New products should default to *not* building billing/tenant systems unless a specific, approved product requirement demands it.
- Follow the same common configuration/security rules already applied across the three implemented products: secrets never committed to source control, configuration externalized, no hardcoded credential fallbacks.

---

## 16. Unresolved Architectural Decisions

These are explicitly **not resolved** by this baseline, consistent with the instruction not to force conclusions the source material hasn't already reached:

1. **Is "tenant" (People) the same concept as "organization" (Voice AI), and what should the canonical Business Suite term be?** Both products independently built real implementations using different names for what is very likely the same real-world concept. Neither report claims authority to settle this for the other. **Decision owner: architecture/management, before Common SaaS design begins.**
2. **Should the canonical membership model support multi-organization membership per user (People's `tenant_memberships` design) or single-organization-per-user (Voice AI's simpler `organization_id`-on-user design)?** Both are real, working, and serve their product's current needs; they are not interchangeable without a migration on one side.
3. **What should happen to People's legacy Express `server/` component?** People's own alignment report recommends formal retirement; this baseline does not execute that recommendation — it remains a decision for whoever owns that historical context.
4. **Should People's and Voice AI's existing tenant/SaaS implementations jointly inform the canonical Common SaaS design, and if so, how?** Both are candidate reference implementations (§19); neither should be assumed as the default template in isolation.
5. **Data-model consolidation decisions internal to People** (dual payroll domain, duplicate `employee_credentials`/`users` tables, two admin-provisioning code paths) — these affect future tenant-scoped reporting but are product-internal decisions, not Business-Suite-wide architecture decisions; flagged here only because they were raised in People's own alignment report as unresolved.

---

## 17. What Is Common Now vs. What Is Future

| Capability | Current Common Architecture | Future Common SaaS |
|---|---|---|
| Identity | Product-local only (3 separate implementations) | Centralized/shared — not built |
| Organizations | Product-local ("organizations" in Voice AI) | Canonical, shared — not built |
| Tenants | Product-local ("tenants" in People) | Canonical, shared — not built (see §5, §16 on naming) |
| Users | Product-local (3 separate `users`/`app_users` tables) | Shared identity — not built |
| Memberships | Product-local, two different designs (People: multi-org; Voice AI: single-org) | Canonical membership model — not built, not decided |
| Roles | Product-local (CRM: page/action; People: 4 roles; Voice AI: 2 roles) | Not a common-platform concept — roles remain product-specific under this baseline's own principle (§7) |
| Permissions | Product-local | Same — product-specific, not centralized |
| Product Access | Does not exist anywhere | A genuine future common-platform capability — "does this org have product X enabled" (§8) |
| Plans | Real in Voice AI only (`plans` table) | Common-platform candidate, needs generalization beyond Voice AI's call-based model |
| Subscriptions | Real in Voice AI only (`subscriptions` table) | Common-platform candidate |
| Billing | Real in Voice AI only (Razorpay-integrated) | Common-platform candidate — not to be duplicated per-product going forward |
| Razorpay | Voice AI's own integration only | If billing centralizes, this becomes a common-platform provider integration, not a per-product one |
| Entitlements | Real in Voice AI only (`entitlement_service.py`, calls-specific) | Common-platform candidate, needs abstraction to a generic usage unit |
| Usage | Real in Voice AI only (call counting) | Common-platform candidate, same abstraction need |
| Quotas | Real in Voice AI only (`monthly_call_limit`) | Common-platform candidate |
| Onboarding | Real self-service in Voice AI (`/auth/workspaces`); partial in People (hardcoded to one tenant); none in CRM | Common-platform candidate — Voice AI's pattern is the strongest current reference |
| Audit | Real, product-local in all three (CRM `activity_log`, People `audit_events`, Voice AI `audit_logs`) | Common-platform aggregation candidate — not built |
| Platform Admin | Does not exist anywhere — each product's "admin" role is scoped to its own tenant/org only | A genuine future common-platform capability — not built |

**The current stage defines boundaries and compatibility. The later stage implements centralized services.** No row in this table should be read as "already common" — every "current" cell describes a product-local implementation, not a shared one.

---

## 18. Security Principles

Minimum architecture-level rules, drawn from actual findings across the three products (not a penetration-test report):

- **Tenant isolation**: every tenant/organization-scoped query must filter by the tenant/organization identifier resolved server-side, never a client-supplied value. Voice AI's and (after this stage's fixes) People's implementations meet this; CRM has no tenant concept to isolate yet.
- **Authorization**: every route touching tenant-owned or cross-user data must have an explicit permission check. This baseline's fixes in People closed two routes that had none; Voice AI's router-level gating pattern (§19) structurally reduces the risk of this class of gap recurring.
- **Provider credentials**: per-tenant/organization provider credentials, where they exist, should be encrypted at rest (Voice AI's Fernet-based `tenant_credentials_service.py` is the only implementation of this today, and the strongest reference pattern found).
- **Secrets**: never committed to source control; `SECRET_KEY`/`JWT_SECRET`-class values must fail the application closed if unset, not fall back to a hardcoded default (CRM and People both confirmed compliant; Voice AI confirmed compliant).
- **Webhook validation**: signature verification wherever the provider supports it (§12) — met by CRM's lead webhook and Voice AI's billing webhook; not yet met by Voice AI's compliance webhook (self-documented, narrow gap) or People's inbound WhatsApp webhook.
- **Audit**: mutating actions on tenant-owned or identity data should be logged — real in all three products today, at the product level.
- **Cross-product access**: none exists, and none should exist outside the API/event/webhook mechanisms in §4, §11, §12.
- **Least privilege**: role/permission checks should scope a user to the minimum access their role requires — each product's own RBAC (§7) is the enforcement point; this baseline does not add a new central mechanism.

---

## 19. Reusable Patterns Identified for a Future Common SaaS Platform

Drawn explicitly from the three alignment reports' own "reusable pattern" analysis — **not everything in any product is assumed reusable**, per each report's own caution against that assumption:

| Pattern | Source | Classification |
|---|---|---|
| Server-resolved tenant/organization context via a single per-request chokepoint (never trust a client-supplied tenant header) | People (`middleware/auth.py`), Voice AI (`current_admin`/`current_user`) | Reusable — both products independently arrived at this same defensive pattern |
| Router/file-level authorization gating an entire set of routes at once | Voice AI (`APIRouter(dependencies=[...])`) | Reusable, and specifically recommended as a convention — structurally prevents the exact class of missing-authorization bug found and fixed in People |
| Encrypted per-tenant/organization provider credential storage with a shared-default fallback | Voice AI (`tenant_credentials_service.py`) | Reusable, directly generalizable to any product needing per-tenant external credentials |
| Genuine self-service tenant/organization signup in one call | Voice AI (`/auth/workspaces`) | Reusable as the strongest current onboarding reference; CRM has none, People's is hardcoded to one tenant |
| Multi-organization membership per user via an explicit join table | People (`tenant_memberships`) | Reusable pattern, architecturally more general than Voice AI's single-organization-per-user model — a candidate for the canonical membership design (§16, undecided) |
| Subscription lifecycle + signature-verified, idempotent payment webhook handling | Voice AI (Razorpay integration) | Needs modification before common use — mechanically reusable, but currently hardcoded to Voice AI's calls-as-usage-unit model |
| Product-specific RBAC (page/action, role catalog, or admin/agent) | All three | **Not** reusable as a common model — each is legitimately product-specific per §7/§8's own principle |
| Billing plan definitions, campaign/call/telephony domain logic, HR domain logic | Voice AI, People, CRM respectively | **Not** reusable — product business logic, not platform patterns |

---

## 20. Development Rules Going Forward

**Allowed without architecture approval** (product teams may proceed independently):
- Normal product feature development
- Product-specific bug fixes
- Product-specific tests
- Product-specific UI changes

**Requires architecture coordination** (must not proceed without it):
- A new tenant model, or expansion of an existing one, in any product
- A new organization model, or expansion of an existing one, in any product
- A new authentication system, or a change to how an existing one issues/validates tokens
- A new shared billing system, or extending an existing product's billing to serve another product
- A new shared permission model that spans products
- Any cross-product database dependency
- Changes to shared API contracts (none exist yet, but this rule applies the moment one is created)
- Changes to shared events (none exist yet, same rule)
- New shared infrastructure (a shared deployment target, a shared message queue, etc.)
- Any new cross-product dependency of any kind

This distinction matters because product development continues in parallel with Business Suite Integration work — teams should not be blocked on routine work, but must not independently create the exact coordination problem this baseline just had to resolve retroactively (People's and Voice AI's independently-built tenant systems).

---

## 21. Deployment Architecture

- **Independent product deployment**: each of the three implemented products deploys on its own — confirmed by three separate, working CI pipelines and three separate Docker Compose setups.
- **Docker/container expectations**: every product should be container-ready with `dev`/`prod`-equivalent build targets. CRM (dual dev/prod Dockerfiles), People (`compose.yaml` + Dockerfiles), and Voice AI (Dockerfiles with native `HEALTHCHECK`) all meet this today.
- **CI expectations**: every product should have its own CI validating tests, build, and Docker image construction. All three do (`crm-ci.yml`, `people-ci.yml`, `voice-ai-ci.yml`), independently verified passing in each product's alignment work.
- **Future CD expectations**: **CD is not implemented for any product.** No deployment target (host, cloud provider, orchestration platform) has been decided anywhere in the repository. This is a management decision, not something this baseline resolves.
- **Environment separation**: no staging or production environment is defined for any product today.
- **Shared infrastructure boundaries**: none exists; each product's infrastructure is entirely its own.

---

## 22. Deferred Work

Explicitly moved to later roadmap stages, not part of Common Architecture:

- Centralized identity platform
- Centralized tenant/organization platform
- Centralized billing
- Centralized subscriptions
- Centralized entitlements
- Centralized usage tracking
- Centralized onboarding
- Centralized platform administration
- Event bus implementation
- Full Business Suite integration (any real cross-product data flow)
- AI Manager
- Scale infrastructure (CD, staging/production environments, observability)

---

## 23. Phase Exit Criteria — Common Architecture Stage

The Common Architecture stage is considered complete for the three currently implemented products against the following criteria:

1. ✅ Product boundaries documented (§2, and each product's own alignment report).
2. ✅ Data ownership documented (§3, and each product's own alignment report's full table).
3. ✅ Authentication boundaries documented (§6).
4. ✅ RBAC boundaries documented (§7, §8).
5. 🟡 Tenant/org direction documented, **but not finally decided** (§5, §16) — documentation is complete; the decision itself is explicitly deferred, by design, not a gap in this stage's documentation work.
6. ✅ API boundaries identified (§10).
7. ✅ Event boundaries identified (§11).
8. ✅ Cross-product DB access prohibited, and confirmed absent in all three implemented products (§4).
9. ✅ Future SaaS dependency points identified (§17, §19).
10. ✅ Product-specific alignment reports completed for all three implemented products.
11. ✅ Known architectural risks documented (§18, and each product's own alignment report's gap list).
12. ✅ Future products have clear architectural rules (§15).

**This stage does not require, and does not claim, centralized SaaS implementation.** Criterion 5's "not finally decided" status is the correct, honest state of this stage — the decision is explicitly reserved for before Common SaaS implementation begins (§5, §16), not before Common Architecture is considered stabilized.

---

## 24. Next Stage: Business Suite Integration

**Initial priorities, in order:**

1. Define the first integration contract(s) — starting from the strongest existing candidate shape, CRM's `/api/integrations/leads` signed-request pattern.
2. Define the first API/event schema(s), following the event shape in §11.
3. Select the first real integration flow (see the recommended reference flow below).
4. Implement the first product-to-product flow.
5. Add integration validation.
6. Define tenant/organization context propagation across the chosen flow — this will surface the §5/§16 naming/membership decision concretely, likely forcing it to resolution faster than a purely abstract discussion would.
7. Define integration security (signing, idempotency, tenant-context validation) for the chosen flow.
8. Continue product development in parallel, governed by §20's coordination rules.

**Recommended first reference flow: Voice AI → CRM**

```
Voice AI
   ↓
Qualified Lead
   ↓
Business Suite Integration
   ↓
CRM
   ↓
Lead creation/update
```

This flow is recommended because Voice AI already has the cleanest internal API boundary and the most mature authorization pattern of the three products, and CRM already has a real, signed, idempotent inbound lead-intake endpoint that is structurally the closest thing to a working integration contract anywhere in the Business Suite today — the two sides of this flow are each other's best-prepared match.

**This document does not implement this flow.** It is a recommendation for the next stage's first concrete step.

---

## 25. Final Executive Statement

Common Architecture V1 establishes the architectural compatibility rules for DigiDARA Business Suite. CRM, People, and Voice AI have completed product-level architecture alignment/stabilization to the extent supported by their current implementations — all three as full, equal members of this same Common Architecture, not under separate or parallel architectures. The next engineering stage is Business Suite Integration. The centralized Common SaaS Platform remains a subsequent implementation stage.
