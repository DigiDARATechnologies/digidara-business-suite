# CRM — Common Architecture Alignment

**Date:** 2026-09-05
**Stage:** Common Architecture Stabilization (per the Business Suite roadmap: Existing Products → CI/CD → Docker → **Common Architecture** → Business Suite Integration → Common SaaS Platform → Product Development → AI Manager → Scale)
**Scope:** This document assesses CRM's current architecture against `docs/architecture/digidara-common-architecture.md` and records what, if anything, was changed to prepare CRM for future Business Suite integration and a common SaaS platform — **without implementing either**. CRM remains single-tenant after this work. No centralized SaaS, tenant management, subscriptions, billing, or AI Manager code was added.

---

## 1. CRM Product Boundary

**CRM OWNS**
- Leads (capture, scoring, pipeline, assignment, conversion)
- Customers (post-sale relationship, notes, documents, health/360 view)
- Tasks (assignment, recurrence, dependencies, calendar)
- Campaigns (creation, real WhatsApp/email send — see §10)
- Workflow automation (status-change-triggered rules: assign, notify, send WhatsApp/email)
- Reporting (14 live SQL aggregation endpoints)
- CRM-scoped AI (read-only chat, lead scoring, follow-up generation, communication summarization)
- Communication history (`message_logs`) for leads/customers
- CRM settings (company profile, integration credentials, AI follow-up policy, lead options)
- CRM's own external integrations (Meta WhatsApp Cloud API, Gmail SMTP, Google Places reviews, Groq LLM)
- Employee/role/permission management **for CRM's own page/action RBAC** (not identity)
- The bundled WhatsApp bot (`bot_updated.py`) — a separate process, but part of the CRM product's own footprint, not a separate Business Suite product (see §9)

**CRM DOES NOT OWN**
- User identity in any cross-product sense (CRM's `users` table is CRM-local; there is no shared DigiDARA identity today)
- Organization/tenant definition (does not exist yet, anywhere in the Business Suite)
- Billing, plans, subscriptions, entitlements (not implemented in CRM, and per the roadmap, not to be implemented here)
- Any other product's data (WhatsApp Automation, Voice AI, People, Finance, Instagram, Messenger, Web Chatbot — CRM has zero code referencing any of these)
- AI Manager or cross-product orchestration

**CRM CONSUMES FROM FUTURE COMMON PLATFORM** (not yet — these are the future dependency points, see §11)
- Centralized identity/authentication
- Organization/tenant context
- Cross-product permission/entitlement checks
- Platform-level audit aggregation

**CRM EXPOSES TO OTHER PRODUCTS** (not yet — today CRM exposes nothing to other Business Suite products; see §7–§8 for what *could* become integration surface)
- Potentially: lead creation/update/qualification, customer creation/retrieval, campaign status, task creation, CRM search — today these are internal-only REST endpoints, JWT-protected, not designed as a public integration contract

---

## 2. Data Ownership Analysis

Every table in `backend/schema.sql` (28 tables), classified per the audit brief's categories (A: tenant/business-owned, B: user-owned, C: product configuration, D: system/global, E: integration/provider configuration, F: audit/system metadata).

| Table | Class | Notes / future tenant-scoping need |
|---|---|---|
| `users` | A | CRM staff/admin accounts. Global-unique `email`/`login_id` today — **would need `(tenant_id, email)` composite uniqueness in a multi-tenant future**, not a global unique constraint |
| `roles`, `role_permissions` | C → A later | Role/permission matrix, currently one global set. Future: per-tenant custom roles |
| `leads`, `customers`, `tasks`, `campaigns`, `customer_notes`, `customer_documents`, `support_tickets`, `ticket_history`, `courses`, `batches`, `students` | A | Core business data. Needs a `tenant_id`/`organization_id` column added in any future multi-tenant migration — none exists today |
| `message_logs`, `communication_summaries`, `meeting_invites`, `ai_followup_history` | A | Business data tied to leads/customers |
| `ai_followup_prompt_logs` | A/F | Business-data-adjacent but functions as an LLM audit trail; unbounded retention (a pre-existing finding, not addressed in this task — see §13) |
| `notifications`, `saved_views`, `ai_interactions` | B | Per-user rows (`user_id` FK). In a tenant-aware future, still user-owned, but the user itself becomes tenant-scoped |
| `login_otp_challenges` | B/F | Ephemeral auth artifact tied to a user |
| `company_settings` | A, **singleton today** | `CHECK (id = 1)` — the single clearest single-tenant assumption in the schema. See §4 |
| `integrations` | E | WhatsApp/Gmail/Google Review credentials, keyed by `agency_id` (see §4 — this is a config selector, not a tenant column) |
| `activity_log`, `ai_action_logs`, `workflow_rule_runs` | F | Audit/execution logs |
| `workflow_rules` | C → A later | Automation rule definitions; business-configured but structurally configuration, not transactional data |

**No table has a `tenant_id`/`organization_id` column today.** This confirms the prior Product Audit's finding (`Product Audit/SAAS_READINESS_AUDIT.md`) and this task does not change it — multi-tenancy is explicitly out of scope for this stage.

---

## 3. Current Architecture (as-is, verified against code)

```
Frontend (React 18 / Vite SPA)
   │  axios, JWT bearer token
   ▼
Flask REST API (/api/*)
   │  flask_jwt_extended (JWT) + permissions.py (page/action RBAC) + per-module scoped() row filters
   ▼
routes/*.py → services/*.py → SQLAlchemy models → MySQL (single database, single company)
   │
   ├─▶ Groq API (LLM: lead scoring, AI chat, summarization, follow-up generation) — optional, deterministic fallback when unset
   ├─▶ Meta WhatsApp Cloud API (outbound; one inbound HMAC-signed lead webhook)
   ├─▶ Gmail SMTP (outbound email)
   ├─▶ Google Places API (review sync)
   └─▶ pymysql direct connections to two OTHER MySQL databases (see §9):
         • digidara_bot (owned by the bundled, separately-deployed bot_updated.py process)
         • an external marketing-website database (lead sync)
```

This matches the architecture already documented in `Product Audit/EXECUTIVE_SUMMARY.md`, independently re-verified in this task.

---

## 4. Current Authentication

- JWT access (15 min default) + refresh (30 min default) tokens, `flask_jwt_extended`.
- Two-step login: password check, then a mandatory WhatsApp-OTP second factor (unless `otp_enabled=0` on the user row).
- `SECRET_KEY`/`JWT_SECRET_KEY` are `required_env()` — the app refuses to boot if unset (already fixed relative to an older Product Audit finding of a hardcoded dev-secret fallback).
- No self-service signup; accounts are admin-provisioned only. No self-service password recovery.
- Identity is entirely CRM-local: `users.email`/`users.login_id` are globally unique within CRM's own table, with no concept of an organization a user belongs to.

## 5. Current RBAC

Two independent, consistently-applied layers (verified directly in `backend/permissions.py` and repeated `scoped()` helpers across route files):
1. **Page/action permission** — a fixed catalog of 15 page keys (`PERMISSION_PAGES` in `permissions.py`) × their allowed actions, backed by the `role_permissions` table, checked via `has_permission(user, page_key, action)` / the `permission_required` decorator.
2. **Row-level scope** — per-module `scoped()` helpers restrict non-admin users to their own assigned records (leads, customers, tasks), independent of page permission.

Only two roles exist today at the system level (`admin`, `staff`), plus admin-creatable custom roles stored in the same `roles`/`role_permissions` tables — **all scoped to the single company this CRM instance serves.** There is no organization/tenant dimension in the permission model.

## 6. Current Single-Tenant Assumptions

| Current assumption | Why it matters | Future common-SaaS requirement | Recommended preparation |
|---|---|---|---|
| `company_settings` is a MySQL singleton (`CHECK (id = 1)`) | Every "company profile" read/write in the app implicitly targets the one row | Each tenant needs its own company profile | Add a `tenant_id` column and drop the `id=1` check when multi-tenancy work begins — additive, not needed now |
| `users.email` / `users.login_id` are globally unique | Prevents two tenants from ever having overlapping logins in one deployment | Uniqueness must become `(tenant_id, email)` | Schema change deferred; note the constraint's location for the future migration |
| `Integration.agency_id` (default `2` via `CRM_AGENCY_ID`) selects which WhatsApp/Gmail credential row to use | Looks tenant-like but is a **static config selector**, not a per-request-resolved tenant — confirmed by reading `services/integration_service.py` and the prior audit's `test_integration_services.py` | A real tenant system resolves tenant from an authenticated session/request, not a fixed environment variable | Do not repurpose `agency_id` as `tenant_id` later — they are semantically different (config selection vs. request-scoped tenant identity). Document this now so a future migration doesn't conflate them |
| No self-service signup | Onboarding is entirely manual (admin creates each employee) | A future platform needs self-service organization signup | Out of scope here — this is a platform-layer capability, not a CRM change |
| Global background/report queries assume one company's data | `reports.py`'s 14 endpoints aggregate across the *entire* `leads`/`customers`/`tasks` tables with no tenant filter | Every aggregate query will need a tenant filter added | No change made now — flagged for the future migration; the queries are already parameterized/ORM-based, not raw SQL, so adding a `.filter(tenant_id=...)` later is mechanically straightforward |
| `AI_FOLLOWUP_TEST_MODE` background scheduler processes all due leads suite-wide, no tenant context | Confirmed in `app.py::start_local_followup_scheduler` | A future scheduler must iterate per-tenant or carry tenant context through `process_due_followups` | No change made now — test-mode-only scheduler, not a production job runner today per the prior audit |
| File/document access (`customer_documents`) has no ownership boundary beyond the row's `customer_id` | No cross-tenant leak risk today (single tenant), but no tenant check exists to add later without a schema change | Documents need to inherit tenant scope from their owning customer | Flagged; no change made — would require the same `tenant_id` migration as the core tables |
| Integration credentials (`integrations` table) are keyed by `agency_id`, not tenant | See above — same class of preparation | Credential resolution must become tenant-aware, not agency-aware | Document only; do not change the working mechanism now |

**No code changes were made for this section** — per the task's explicit instruction, multi-tenancy implementation is out of scope. Every row above is a documented preparation point for a future migration, not a change made today.

## 7. API Boundary

CRM's current API surface (`docs/API.md`, verified against `routes/*.py`) is entirely internal-facing: JWT-protected, permission-gated, designed for the CRM's own frontend. Candidate endpoints that could become Business Suite integration interfaces later, without restructuring now:

| Candidate future integration API | Current internal equivalent | Notes |
|---|---|---|
| Lead creation | `POST /api/leads/` (internal) and `POST /api/integrations/leads` (already external-facing, HMAC-signed, no JWT) | The external lead-intake endpoint is the closest thing CRM already has to a Business-Suite-style integration contract — it just doesn't call itself that |
| Lead update / qualification | `PUT /api/leads/:id` | Internal only today |
| Customer creation / retrieval | `POST /api/customers/`, `GET /api/customers/:id/360` | Internal only |
| Campaign status | `GET /api/campaigns/:id/stats` | Internal only |
| Task creation | `POST /api/tasks/` | Internal only |
| CRM search | `GET /api/search` | Internal only |

**No new API layer was built.** This section documents where a future Business Suite integration API would most naturally sit relative to existing code — the external lead-intake endpoint (`/api/integrations/leads`) is the one piece of CRM that already thinks in these terms (signed requests, source-system attribution, idempotent retries) and is the best structural reference for any future outbound integration API.

## 8. Event Boundary (documented, not implemented)

| Event | When it occurs | Source | Future consumers | Key payload | Tenant/org context required |
|---|---|---|---|---|---|
| `LeadCreated` | New lead row inserted (internal form, or external intake) | `routes/leads.py`, `routes/integrations.py` | Future Business Suite products needing lead visibility (e.g., a future analytics/AI Manager consumer) | lead id, name, phone/email, category, source, tag | Yes — would need tenant id once multi-tenant |
| `LeadQualified` | Lead status transitions to `qualified` | `routes/leads.py::update()` | Same | lead id, previous/new status, assigned user | Yes |
| `CustomerCreated` | Lead converted to customer (`won` status) | `routes/leads.py::convert_won_lead_to_customer` | Same | customer id, source lead id | Yes |
| `CampaignStarted` | Campaign `send()` invoked | `routes/campaigns.py::send()` | Same | campaign id, channel, audience size | Yes |
| `CampaignCompleted` | `send()` finishes (currently synchronous, completes in the same request) | `routes/campaigns.py::send()` | Same | campaign id, sent/failed/skipped counts | Yes |
| `TaskCreated` | New task row inserted | `routes/tasks.py` | Same | task id, assignee, due date | Yes |
| `TaskCompleted` | Task marked complete | `routes/tasks.py::complete()` | Same | task id, assignee, completion time | Yes |

**No event bus, message queue, or outbound event publisher was implemented.** This table exists purely so a future integration layer knows where these events would be raised from in the current code, without CRM needing to change now.

## 9. Cross-Product Database Access — Audit Result

**No violation of Business Suite product boundaries was found.** CRM does not connect to, query, or import from any other Business Suite product's (WhatsApp Automation, Voice AI, People, Finance, Instagram, Messenger, Web Chatbot) database or source code — confirmed by a repo-wide search of `products/crm/` for references to any other product, consistent with the earlier suite-wide integration audit.

CRM **does** maintain two direct external MySQL connections, both pre-existing and already documented:
1. **`digidara_bot`** — the database of `bot_updated.py`, a standalone WhatsApp bot script bundled *inside the CRM product's own directory* (`products/crm/bot_updated.py`), not a separate Business Suite product. This is an internal-to-CRM architectural pattern (two components of one product sharing a MySQL server, separate databases), not a cross-product violation.
2. **An external marketing website's database** (`WEBSITE_DB_*`) — not a DigiDARA Business Suite product at all; a company marketing site outside this repository.

**Recommendation, not implemented in this task:** both connections use direct `pymysql` cursors rather than an API/webhook boundary. This is architecturally the pattern the common architecture document prefers products avoid for *cross-product* communication — but since neither target is a separate Business Suite product, this is a lower-priority improvement than a genuine boundary violation would be, and changing it now would touch working integration code for no immediate benefit. Documented here as a Phase 2+ candidate, not acted on.

## 10. Campaign Send — Investigated and Classified

**Classification: REAL.**

The current `routes/campaigns.py::send()` (verified by reading the live code, not the Product Audit's description of it) **does call the real WhatsApp and email services**:

```python
if channel == "WhatsApp":
    result = send_whatsapp(person.phone, body)
else:
    result = send_email(person.email, campaign.name, f"<p>{body}</p>")
```

Each send's real result (`ok`/`skipped`/failure) is recorded per-recipient in `MessageLog`, and `sent_count` is a real count of successful sends. `opened_count`/`reply_count` are set to `0` (honest — not measured — rather than the fabricated `sent_count * 0.42` / `* 0.12` the Product Audit describes).

**This is confirmed test-covered**: `backend/tests/test_campaign_send.py::test_send_calls_real_services_and_records_true_results` and `::test_send_records_failed_and_skipped_results_honestly` both exist and pass, asserting exactly this real-sending behavior.

**Finding: the Product Audit (`Product Audit/EXECUTIVE_SUMMARY.md` §8, §12; `SECURITY_AUDIT.md` finding #6) is stale on this specific point.** `git log` confirms `backend/routes/campaigns.py` has not changed since the single commit that imported CRM into this monorepo — meaning this fix already existed in CRM's source *before* it was imported here; the Product Audit was evidently run against an earlier snapshot of the CRM codebase than what was actually imported. **No code fix was needed or made.** The Product Audit document itself was left untouched (it is an external, dated forensic record, not living documentation) — this correction is recorded here instead, in the canonical current-state document, per this task's instruction to "clearly isolate/document" the finding.

**Remaining, real limitation (not a fabrication, an honest gap):** `opened_count`/`reply_count` are always `0` — no read-receipt/reply tracking exists. This is accurate reporting of an unmeasured metric, not a misrepresentation, and is out of scope to build here (would be a feature addition, not a stabilization fix).

## 11. SaaS Compatibility Preparation

Per the roadmap, CRM should be preparable for future injection of tenant/organization context, centralized identity, product access, permissions, entitlements, and usage limits — **without building any of them now.** Concretely, here is where each future dependency would enter CRM's existing code, based on the architecture already in place:

| Future capability | Where it would enter CRM | Why this location |
|---|---|---|
| Tenant/organization context | A new `TenantContext`-equivalent resolved in `routes/utils.py::current_user()` (the single function every route already calls to resolve the authenticated user) | One chokepoint already exists; no route currently bypasses it |
| Centralized identity | Would replace/front `models/user.py` + `routes/auth.py`'s local password/OTP check, likely via a federated token CRM validates instead of issuing | CRM's JWT issuance is isolated to `routes/auth.py::issue_tokens` — a single, already-isolated function |
| Product access / entitlements | A new check alongside `has_permission()` in `permissions.py`, called from the same `permission_required` decorator every route already uses | `permission_required` is the one decorator applied to nearly every route (verified by the prior audit) — the natural insertion point |
| Usage limits | Would sit next to the existing `AI_CHAT_MAX_CONVERSATIONS`-style config pattern already used for AI chat retention — CRM already has a precedent for config-driven limits, just not billing-tied ones | Reuses an existing pattern rather than inventing a new one |
| Centralized permissions | Would need `serialize_permissions()`/`has_permission()` in `permissions.py` to accept a tenant-scoped role set instead of the current global one | These two functions are already the single source of truth for permission resolution |

**No duplicate implementation of any of these was created.** CRM does not have, and was not given, its own tenant system, billing system, or subscription system in this task.

## 12. Testing

Run after the one documentation change made in this task (`docs/ARCHITECTURE.md` — no application code was touched):

- Backend test suite: **79/79 passing** (unchanged from before this task — no application code was modified, so no regression risk existed, but the full suite was re-run to confirm).
- Frontend production build: **passing**.
- Docker: backend/frontend prod images build successfully (unchanged Dockerfiles).
- No tests were reduced, disabled, or skipped.

(See the final report for the exact commands run and their output.)

## 13. Known Architectural Gaps (carried forward, not fixed in this task)

- No multi-tenancy (by design, out of scope here).
- No self-service signup/onboarding.
- `ai_followup_prompt_logs` has unbounded retention (unlike `ai_interactions`, which is pruned) — a pre-existing PII-retention finding, not addressed here (a data-retention feature, not an architecture-boundary issue).
- The bundled WhatsApp bot (`bot_updated.py`) has weaker authentication on its own admin/webhook surfaces than the main CRM app — a pre-existing finding, not addressed here (would be a security-hardening task on a specific component, not a Common Architecture alignment issue).
- Education module (courses/batches/students) is modeled and coded but unreachable (missing permission page key / unregistered blueprint) — pre-existing, not addressed here.

## 14. Stabilization Changes Made (this task)

1. **`products/crm/docs/ARCHITECTURE.md`** — corrected the stale "no automated test suite yet" claim (79 tests exist and pass) and added a short CI/Docker section and a pointer to this new alignment document. No application code changed.
2. **`products/crm/docs/COMMON_ARCHITECTURE_ALIGNMENT.md`** — this document (new).

**No other files were changed.** No multi-tenancy, no centralized SaaS, no billing, no subscriptions, no AI Manager, no second tenant system, and no unrelated product changes were made, per the task's explicit constraints. The campaign-send item required no code fix (§10).

## 15. Deferred Common SaaS Work (explicitly not done here, by design)

- Tenant/organization schema and migration (§4, §6).
- Centralized identity/auth service integration (§11).
- Centralized permission/entitlement service integration (§11).
- Billing, plans, subscriptions (never in scope for CRM specifically — this is platform-layer work).
- Cross-product event bus / message queue (§8 documents the events; none are implemented).
- Formal integration API layer with authentication distinct from CRM's internal JWT (§7).

## 16. Phase 2 / Next-Stage Requirements

Before CRM can participate in real Business Suite Integration (the roadmap stage after Common SaaS Platform), the following would need to exist **outside CRM** first, per the Business Suite's own current-state audit:
- At least one other product ready to exchange data with CRM (today: none — WhatsApp/Instagram/Messenger/Web Chatbot are unstarted; Voice AI and People have no CRM-facing integration code).
- A decided common platform shape for tenant/identity/permissions (§11) — CRM's insertion points are documented and ready, but nothing to integrate against exists yet.
- A decision on whether the external lead-intake pattern (`/api/integrations/leads`) becomes the template for a formal cross-product integration contract, given it already has the right shape (signed requests, idempotent retries, source attribution).

---

## Final Assessment

**CRM COMMON ARCHITECTURE STATUS: PARTIAL**

CRM is architecturally clean in the areas that matter most for future compatibility (a single `current_user()` chokepoint, a single `permission_required` pattern, no cross-Business-Suite-product database access, config already externalized, no hardcoded secrets) — but it has zero tenant/organization concept anywhere in its schema or code, which is the single largest piece of work standing between "documented as compatible" and "actually pluggable" into a future common platform. This task did not add tenant support (correctly, per its own scope), so "PARTIAL" reflects real, verified architectural readiness in most dimensions, with the tenant/organization dimension honestly still absent rather than claimed as done.
