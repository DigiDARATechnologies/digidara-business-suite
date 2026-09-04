# People — Common Architecture Alignment

**Date:** 2026-09-05
**Stage:** Common Architecture Stabilization (per the Business Suite roadmap: Existing Products → CI/CD → Docker → **Common Architecture** → Business Suite Integration → Common SaaS Platform → Product Development → AI Manager → Scale)
**Scope:** This document assesses People's existing, real, self-built SaaS/tenant foundation against `docs/architecture/digidara-common-architecture.md`, records what was fixed to close confirmed tenant-isolation gaps, and identifies what remains People-specific versus what will eventually move to a Common SaaS Platform. **People's existing tenant work is not replaced, redesigned, or discarded by this task.** No second tenant system, no new billing architecture, and no centralized SaaS platform were built here.

**Verification method:** Every claim in this document was checked directly against code, migrations, and a live test/build/Docker run — not taken from `docs/*.md` at face value. Several of the source documents listed in §1 contain claims that this task found to be stale or contradicted by the actual code; those are called out explicitly rather than repeated as fact.

---

## 1. Current People Architecture

- **Backend**: Flask 3 monolith, blueprint-per-domain, raw parameterized SQL via `mysql-connector-python` (`backend/db.py`). **Inconsistency found**: two route files (`admin_payroll.py`, `notifications.py`) define their own `pymysql`-based `get_db_connection()` instead of using the shared one — two MySQL client libraries coexist for no functional reason. Not changed in this task (cosmetic/consistency issue, not a tenant-boundary issue).
- **Frontend**: React 18 + TypeScript + Vite 5 + Wouter + Tailwind/Radix.
- **Legacy Express server** (`server/`): present but confirmed dead — see §11.
- **Database**: MySQL. **Two coexisting schema-definition paths**: an imperative bootstrap in `backend/db.py::init_db()` (`CREATE TABLE IF NOT EXISTS` + ad-hoc `ALTER`/`SHOW COLUMNS` checks) plus an ordered migration ledger (`backend/migrations/runner.py`, versions 001–002). `routes/settings.py::ensure_settings_schema()` and `db.py` both independently define `company_profile`/`user_settings` DDL. This is a real structural duplication, not fixed here (higher-risk than warranted for this stage — the migration correctly backfills `tenant_id` regardless of which path created the table first).
- **APIs**: broad REST surface under `/api/*`.
- **Authentication**: JWT (HS256, 1h access) + DB-persisted refresh tokens (7d) — see §3 for a confirmed unfixed gap.
- **Authorization**: centralized permission map in `backend/authorization.py` — see §5.
- **Tenant context**: real, but **not a discrete `TenantContext` object** — implemented as attributes on Flask's `g` (`g.tenant_id`, `g.membership`, `g.employee_id`, `g.user_role`, `g.permissions`), set once per request in `middleware/auth.py`. Functionally equivalent to what `TENANT_ISOLATION_MODEL.md`/`SAAS_TARGET_ARCHITECTURE.md` describe, but those documents' repeated use of the proper noun "TenantContext" overstates that a discrete, independently-testable class exists — it doesn't. Not changed in this task (a naming/structure mismatch between docs and code, not a functional gap).
- **Audit**: `services/audit_service.write_audit()` — real, best-effort, redacts sensitive keys.
- **Account activation**: real, token-based (`account_activation_tokens` table, `routes/auth.py::activate_account`/`resend_activation`).

## 2. Existing Tenant/SaaS Foundation — What Is Valid, Partial, or Must Move to Common SaaS

**WHAT IS VALID** (independently verified against migration SQL and live-run tests, not just documentation):
- `tenants`, `tenant_memberships` (FK-constrained), `audit_events`, `account_activation_tokens` tables — real, created by `backend/migrations/versions/001_phase1_saas_foundation.py`.
- `tenant_id` added, backfilled, and made `NOT NULL` on `employees, attendance, employee_checkins, leave_requests, payments, payroll, activity, employee_documents, resignation_requests, notifications, announcements, events, company_profile` — real, confirmed by reading the migration directly.
- 15 tenant-first composite indexes added by `002_phase2a_tenant_indexes.py` — real.
- Every authenticated request re-resolves membership/tenant from the database (never trusts a client-supplied tenant header) — real, confirmed in `middleware/auth.py`, test-covered (`tests/tenancy/test_tenant_context.py`).
- Password hashing (bcrypt), the `AI_SQL_ENABLED` kill switch, and the legacy-server-is-dead determination — all real, all confirmed.

**WHAT IS PARTIAL** (real foundation, with confirmed gaps — four were fixed in this task, see §14):
- Tenant-scoping was **not** actually applied consistently across every route that touches tenant-owned data. Two routes (`settings.py::update_admin_password`, `auth.py::update_credentials`/`delete_credentials`) allowed cross-tenant mutation of user accounts — **fixed in this task, see §14**. `TENANT_COVERAGE_MATRIX.md`'s "COMPLETE" rating for "Company profile/settings" was contradicted by this finding before the fix.
- Refresh tokens are stored in plaintext with no rotation on refresh — a genuine unfixed gap, self-disclosed in `PHASE1_IMPLEMENTATION_REPORT.md`'s own "remaining risks," not addressed in this task (would be a larger auth-flow change, not a small tenant-boundary fix).
- Password-reset OTP is stored in plaintext, and `verify-reset-token` has no rate limit (brute-forceable) — self-disclosed in `SAAS_CURRENT_STATE_AUDIT.md`, not addressed here (general auth hardening, not a tenant-boundary issue).
- Profile pictures are served from a public, unauthenticated route with no tenant/ownership check — self-disclosed as a known remaining risk in `PHASE1_IMPLEMENTATION_REPORT.md`, not addressed here (would require reworking file serving, a larger change than warranted for this stage).
- `routes/whatsapp.py`'s attendance-report preview/send routes called service functions without passing `tenant_id`, guaranteeing a `TypeError` on every real call — **fixed in this task, see §14**. This was a runtime bug, not a documented risk.
- `routes/sync.py`'s HikCentral trigger route had its authorization decorator commented out ("for easy initial testing") — **fixed in this task, see §14**.

**WHAT IS PRODUCT-SPECIFIC** (correctly local to People, should not move anywhere):
- Employee/attendance/leave/payroll/document/resignation business logic and schema.
- The `ROLE_PERMISSIONS` permission catalog (`employee.*`, `payroll.*`, `leave.*`, `documents.*`, etc.) — these are People's own action permissions, analogous to CRM's `PERMISSION_PAGES`.
- HikCentral integration, WhatsApp attendance reports, the AI HR assistant.

**WHAT MUST EVENTUALLY MOVE TO COMMON SAAS** (not moved in this task — these are the future dependency points, see §12):
- Tenant/organization identity resolution itself (`tenants`, `tenant_memberships`) is exactly the kind of capability `digidara-common-architecture.md` §3 reserves for a future shared platform layer ("Organizations, Tenants, Users... should not be independently recreated inside every product"). **People built this before a shared platform existed** (see the timeline note in §7) — it is real, working, substantially ahead of CRM (which has no tenant concept at all), and should be treated as a serious reference design for the eventual shared platform, not discarded in favor of building a second one from scratch.
- Centralized identity/SSO across products (People currently authenticates entirely independently, like CRM and Voice AI).
- Billing/plans/subscriptions — **not present in People's code at all** (confirmed: no `plans`/`subscriptions`/billing tables or code found anywhere in the migrations or routes). `SAAS_TARGET_ARCHITECTURE.md` describes this as a future plane; it remains undesigned-in-code, consistent with the document's own framing.

## 3. Current Authentication

JWT access (1h) + DB-persisted refresh (7d, `secrets.token_hex(64)`, plaintext, non-rotating — a confirmed, self-disclosed, unfixed gap). Bcrypt password hashing throughout, no plaintext password storage. Self-service signup (`POST /api/signup`) exists but is hardcoded to a single legacy tenant slug (`'digidara'`) — not general multi-tenant onboarding. Admin-provisioned employee creation correctly requires activation (random unusable initial password + emailed activation token) — but a second, older code path (`POST /api/assign-credentials`) still creates an immediately-usable password with no activation step, an inconsistency between two ways of doing the same conceptual action. Not changed in this task (a design/consolidation decision, not a small fix — see §16 required decisions).

**Common Platform Identity vs. People Authorization:**
- **Common Platform (future)**: user identity itself, cross-product SSO, organization/tenant membership resolution.
- **People (today, and correctly so)**: employee-specific authorization (`employee.self.read`, `payroll.self.read`, etc.), People's own RBAC roles, People's own session/token issuance.

People's authentication is already isolated enough that swapping the token-issuance step for a future centralized identity call would touch a bounded surface (`routes/auth.py`'s login/token functions) without needing to change `authorization.py` or any route's permission checks.

## 4. Current RBAC

`backend/authorization.py` (51 lines) is the entire engine: `ROLE_PERMISSIONS` dict with 4 roles (`PLATFORM_SUPER_ADMIN` — wildcard `"*"`, `COMPANY_ADMIN`, `HR_ADMIN`, `EMPLOYEE`), `require_permission(permission)` decorator, `can_access_employee()` for self-vs-admin row scope. Permission strings found in code exactly match `RBAC_PERMISSION_MATRIX.md`'s documented list — verified. `require_admin` is a compatibility alias for `require_permission("employee.read")`.

**Gap found, not previously surfaced in the RBAC matrix document**: several routes with clear admin intent had no permission decorator at all (`activity.py::assign_task`, `activity.py`'s `/admin/all`, several `attendance.py` read routes, and the two credential-management routes fixed in §14). `RBAC_PERMISSION_MATRIX.md` only documents permissions that *are* enforced somewhere — it does not surface routes where enforcement is silently absent, which is why these gaps existed undetected. Only the two most severe (cross-tenant account mutation) were fixed in this task; the others are read-heavy internal-visibility gaps (any authenticated employee can see other employees' attendance/tasks within their own tenant) rather than cross-tenant leaks, and are recorded as a deferred item (§13/§15) rather than fixed here, to keep this task's footprint to genuine tenant-boundary violations.

**COMMON (future) vs. PEOPLE, applied to RBAC specifically:**
- **Common**: user administration (which users can log in at all), product access (does this tenant have People enabled), subscription administration.
- **People**: employee management, attendance, leave, payroll, performance, HR documents — all of `ROLE_PERMISSIONS` as it exists today is People-specific and correctly so.

## 5. Data Ownership

| Table | Tenant-scoped? | Classification |
|---|---|---|
| `employees`, `attendance`, `employee_checkins`, `leave_requests`, `payments`, `payroll`, `activity`, `employee_documents`, `resignation_requests`, `announcements`, `events` | Yes (`tenant_id NOT NULL`, migration 001) | Tenant/business-owned |
| `notifications` | Yes, but seeded to the legacy tenant rather than backfilled from a clear parent — a documented caveat in the migration itself | Mixed tenant/global |
| `company_profile` | Yes (migration 001), but see §1's duplicate-DDL note | Tenant-owned |
| `users` | No, by design | Global identity — **this is exactly the table the two fixed bugs mutated cross-tenant; see §14** |
| `employee_credentials` | No | Duplicate/legacy identity table, still populated in parallel with `users` — a real duplication, not addressed in this task |
| `refresh_tokens`, `password_resets`, `account_activation_tokens` | No, by design (identity-scoped via `user_id`) | Global/identity-owned |
| `user_settings` | No, by design | User-owned |
| `tenants`, `tenant_memberships`, `audit_events` | N/A (control-plane tables) | System/control-plane |
| `leads` | No, by design | Platform/public (pre-auth marketing capture) |

**Payroll/payments**: two parallel domains (`payments`/`payroll.py` vs. the richer `payroll` table/`admin_payroll.py`) both correctly tenant-scoped, but the dual-model design is an acknowledged, unresolved ambiguity per `SAAS_MIGRATION_PLAN.md`'s own blockers list — not resolved in this task (a data-model consolidation decision, not a small fix).

**Documents**: tenant-owned, correctly scoped; stored as UUID filenames rather than the tenant-prefixed key structure `SAAS_TARGET_ARCHITECTURE.md`'s target design describes — a partial implementation of the target file-key scheme, not changed here.

## 6. Tenant Isolation — Verified Route-by-Route

This is the section where documentation claims were most directly tested against code. **Before this task's fixes:**

| Route | Tenant-scoped? | Fixed? |
|---|---|---|
| `employees.py`, `documents.py`, `payments.py`, `me.py`, `attendance.py`, `checkin.py`, `leave.py`, `approvals.py`, `admin_payroll.py`, `payroll.py`, `resignation.py`, `notifications.py`, `settings.py` company-profile routes, `chatbot_live_data.py` | Yes | Already correct |
| `settings.py::update_admin_password` | **No** — cross-tenant admin password overwrite | ✅ **Fixed in this task** |
| `auth.py::update_credentials` / `delete_credentials` | **No** — cross-tenant user role/email/password/suspension mutation | ✅ **Fixed in this task** |
| `employees.py::serve_profile_picture` | No — public route, no ownership check | Not fixed (self-disclosed known risk, needs a storage rework) |
| `sync.py::trigger_sync` | Authorization decorator disabled (not a cross-tenant leak — sync is pinned to one tenant by design — but missing an auth gate on an operationally sensitive trigger) | ✅ **Fixed in this task** |

**Why the existing test suite didn't catch the two cross-tenant bugs**: the tenancy test suite includes one structural test (`test_phase2a_domain_isolation.py`) that only checks for the *presence* of certain substrings (like `g.tenant_id`) in source files, rather than exercising the actual endpoints. It would not have caught either bug. The two behavioral tenancy tests that do exist (`test_tenant_context.py`, `test_employee_isolation.py`) simply didn't cover these two specific routes. **New behavioral tests covering exactly these routes were added in this task** (`tests/tenancy/test_credentials_tenant_isolation.py`) — see §14.

## 7. Organization vs. Tenant Mapping

The code and migrations use **only "tenant"** — `tenants`, `tenant_memberships`, `tenant_id`, `tenant_slug`, permission codes like `tenant.settings.read`. "Organization" appears only in planning-document prose, never as a distinct schema concept — no `organizations` table or `organization_id` column exists anywhere. **This task's assessment: "tenant" in People's schema is very likely equivalent to whatever the future Business Suite calls "organization"** in `digidara-common-architecture.md` §3 — they describe the same real-world concept (one business/company using the product). This is a **naming mapping, not two separate concepts requiring reconciliation**.

**Timeline note relevant to this mapping decision**: People's tenant design work is dated 2026-09-03 in its own reports — the same day the very first (minimal) version of the shared common architecture document was created, and before the version with the specific "coordinate before building this independently" language existed (added 2026-09-04). This is not a case of People ignoring an existing rule; the rule didn't exist in an actionable form yet. That context matters for how the eventual mapping decision gets made — People's "tenant" wasn't designed in opposition to a "Business Suite organization" concept; it was designed in the absence of one.

**This task does NOT silently redesign the terminology or rename anything.** Per the explicit instruction in this task, the tenant-vs-organization mapping is flagged as **a required management/architecture decision** — see §16.

## 8. Configuration Ownership

| Configuration | Owner |
|---|---|
| `SECRET_KEY`, `JWT_SECRET`, `DB_*`/`DATABASE_URL`, `CORS_ORIGINS` | People product configuration (would become Common Platform configuration if/when centralized identity replaces People's own JWT issuance) |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` (first-run seed) | People product configuration |
| `ACCOUNT_ACTIVATION_URL`, `MAIL_*` | People product configuration (email delivery) |
| `PRIVATE_DOCUMENT_ROOT`, `PROFILE_PICTURE_ROOT` | People product configuration |
| `AI_SQL_ENABLED` | People product configuration (security kill-switch) |
| `PG_*` (HikCentral), `HIKCENTRAL_SYNC_INTERVAL_MINUTES` | External provider configuration |
| `WHATSAPP_*` (present in `config.py`, **missing from `.env.example`** — a real documentation gap for any new deployer) | External provider configuration |
| Leave/attendance/payroll policy (holiday calendars, leave types, accrual rules) | **Hardcoded today** (`company_holidays.py`), not env-driven — this would become **tenant-specific future configuration** once multiple tenants need different policies; currently there is only one operative tenant in practice |
| `BYPASS_GEOFENCING` (defaults to `True` in source) | People product configuration — flagged as a real HR-policy control shipping in a permissive default, not changed in this task (a policy decision, not an architecture-boundary fix) |

No new central configuration service was introduced, per the task's constraint.

## 9. API Boundary

Candidate future Business-Suite-facing APIs, all currently internal-only (JWT + tenant-membership gated, not designed as a cross-product contract):

| Future integration API | Current internal equivalent |
|---|---|
| Employee (create/read/update) | `POST/GET/PUT /api/employees/*` |
| Attendance | `GET /api/attendance/*`, `POST /api/checkin`, `/checkout` |
| Leave | `POST /api/leave/apply`, `GET /api/leave/history` |
| Payroll | `admin_payroll.py`/`payroll.py` routes |
| Performance | `activity.py` routes |
| HR documents | `documents.py` routes |

**APIs People would eventually consume from Common SaaS** (none exist yet): centralized identity/login, product-access/entitlement checks, cross-tenant platform administration. No new API framework was built in this task, per its explicit constraint.

## 10. Event Boundary (documented, not implemented)

| Event | Producer | Potential consumers | Tenant context required | Security implication |
|---|---|---|---|---|
| `EmployeeCreated` | `routes/employees.py::create_employee` | Future onboarding/notification consumers | Yes | Must carry tenant_id, never a global broadcast |
| `EmployeeActivated` | `routes/auth.py::activate_account` | Future audit/notification consumers | Yes | Activation tokens are single-use; an event should not leak the token itself |
| `LeaveApproved` | `routes/approvals.py` | Future payroll/notification consumers | Yes | — |
| `PayrollProcessed` | `admin_payroll.py`/`payroll.py` finalize routes | Future Finance product (once it exists) | Yes | Payroll data is highly sensitive; any future event payload must be minimal (status/id, not amounts) |
| `AttendanceRecorded` | `routes/checkin.py` | Future analytics consumers | Yes | Contains GPS/location data — sensitive |
| `EmployeeOffboarded` | `routes/resignation.py` (on finalized resignation) | Future access-revocation consumers across products | Yes | Should trigger de-provisioning in any product with cross-product identity, once that exists |

No event bus was implemented — this table exists purely to document where these events would originate in the current code.

## 11. Legacy Express Server (`server/`) — Verdict

**Confirmed dead in production, verified from multiple independent angles, no code change made:**
- Not started by `compose.yaml` (only `mysql`, `backend`, `frontend`, `scheduler` services exist).
- `server/package.json`'s `start` script intentionally throws (`"Legacy Express backend is disabled; use backend/app.py"`).
- No authentication middleware at all in `server/server.js`; permissive unrestricted CORS.
- Its own `employees` table schema is genuinely incompatible with the Flask backend's (`name` vs. `first_name`/`last_name`, `salary INT` vs. `basic_salary DECIMAL`, etc.) — confirmed by direct comparison of both schema definitions.
- Zero references to it anywhere in the frontend (`client/src`).

**Recommendation: retire it formally rather than leave it in an ambiguous "legacy" state indefinitely.** It is not doing any harm sitting inert (it cannot be started in production, and nothing references it), but its continued presence in the repository invites exactly the kind of confusion this audit had to spend effort resolving. This task does not delete it — deletion is a bigger, more permanent decision than this stabilization task's scope, and the existing `docs/LEGACY_BACKEND_DECISION.md` already documents the reasoning to keep it as a reference — but formal retirement (removal, or an explicit archival branch) is recommended as a near-term follow-up, not deferred indefinitely.

## 12. Common SaaS Future Dependencies — Where They Enter People

| Future capability | Where it would enter People's existing code |
|---|---|
| Centralized identity/SSO | `routes/auth.py`'s login/token-issuance functions — already the single point where tokens are minted |
| Tenant/organization resolution from a shared platform | `middleware/auth.py`'s per-request membership resolution — already the single chokepoint every authenticated request passes through |
| Product access / entitlements | A new check alongside `require_permission()` in `authorization.py`, reusing the same decorator pattern every route already uses |
| Platform-level audit | `services/audit_service.write_audit()` — already the single audit-writing function; a future platform audit sink could be added here without touching call sites |
| Billing/usage limits | Would need a new table/service; nothing in People's current code assumes or blocks this |

No duplicate implementation of any of these was created in this task.

## 13. Architectural Gaps (carried forward, not fixed in this task)

- Two coexisting schema-definition paths (imperative bootstrap in `db.py` + ordered migrations).
- Two MySQL client libraries used inconsistently across route files.
- Plaintext, non-rotating refresh tokens; plaintext password-reset OTP with no rate limit on verification.
- Public, unauthenticated profile-picture serving route.
- Duplicate `employee_credentials` table maintained in parallel with `users`.
- Two parallel payroll domains (`payments`/`payroll` vs. `payroll` table) with no consolidation decision made.
- Dead code in the public chatbot's lead-capture funnel (a `try/except` returns early before the OTP/lead-capture code can ever run) — a real regression, unrelated to tenant boundaries, flagged for separate follow-up.
- Two background jobs (resignation auto-processing, daily WhatsApp attendance report) are registered only in `app.py`'s `if __name__ == '__main__':` block, which never executes under the documented Gunicorn/Docker production path — they silently never run in production as currently deployed. Not fixed in this task (would require restructuring the scheduler service, a larger operational change).
- Documentation/reality drift: implementation reports cite 17–25 passing tests and 3,168 built frontend modules; the actual current numbers (before this task's additions) were 45 tests and 3,305 modules. Not a functional problem, but worth a maintenance note.

## 14. Stabilization Changes Made (this task)

All five changes are small, surgical, and directly address confirmed tenant-context/authorization inconsistencies — none redesign People's tenant system, add a second one, or touch billing:

1. **`backend/routes/settings.py::update_admin_password`** — added `@require_admin` (previously had **no** authorization decorator at all) and scoped the password-reset `UPDATE` to the caller's own tenant via a join against `tenant_memberships`. Previously, any authenticated user of any role in any tenant could overwrite any admin's password in any tenant by supplying a guessed/known username.
2. **`backend/routes/auth.py::update_credentials`** and **`delete_credentials`** — added an explicit tenant-membership check before allowing any mutation, matching the pattern already used correctly by the adjacent `get_credentials` route in the same file. Previously, a Company Admin in one tenant could change another tenant's user's role/email/password or suspend their account by supplying that user's numeric ID.
3. **`backend/routes/whatsapp.py`** — passed `g.tenant_id` through to `build_daily_attendance_report()`/`send_daily_attendance_report()`, which require it as a positional argument. Previously, both routes would raise `TypeError` on every real call.
4. **`backend/routes/sync.py`** — re-enabled authorization on the HikCentral sync trigger (`@require_admin`), replacing a commented-out reference to a decorator (`@token_required`) that no longer exists in the codebase.
5. **`backend/tests/tenancy/test_credentials_tenant_isolation.py`** (new) — 6 tests directly covering the two cross-tenant fixes (rejection of cross-tenant credential mutation/deletion, rejection of cross-tenant admin password reset, permission enforcement on the password route, and same-tenant success paths as a sanity check).

**No other files were changed.** No tenant system redesign, no new billing, no new subscriptions, no centralized SaaS platform, no replacement of People's architecture with Voice AI's or any other product's.

## 15. Deferred Work (explicitly not done here, by design)

- Consolidating the two schema-definition paths (`db.py` imperative bootstrap vs. migrations).
- Consolidating `employee_credentials` into `users`, or vice versa.
- Consolidating the `payments`/`payroll` dual payroll domain.
- Refresh-token rotation/hashing, password-reset OTP hashing, rate-limiting `verify-reset-token`.
- Reworking profile-picture storage to be tenant/ownership-checked.
- Fixing the dead public-chatbot lead-capture code path.
- Rewiring the two background jobs to actually run under the Docker production deployment.
- Any centralized identity, billing, subscriptions, or platform administration — explicitly out of scope for this stage.

## 16. Required Decisions (management/architecture, not resolvable by this task alone)

1. **Is People's "tenant" the same concept as the future Business Suite's "organization"?** This task's assessment (§7) is yes, as a naming equivalence — but this should be confirmed as a decision, not inferred silently, before any future common platform migration assumes it.
2. **Should People's real tenant/SaaS foundation serve as the reference design for the eventual Common SaaS Platform**, given it is the most mature tenant implementation among the products that have one (ahead of CRM, which has none)? Voice AI has an independently-built, also-mature tenant/billing system — both should be weighed together, not in isolation.
3. **What should happen to the legacy Express `server/` component** — formal retirement/removal, or continued retention as a reference? (This task's recommendation: retire it formally — see §11 — but the decision belongs to whoever owns that historical context.)
4. **Should the two parallel payroll domains and the duplicate `employee_credentials`/`users` tables be consolidated**, and if so, in which direction? This affects future tenant-scoped reporting and is a data-model decision, not an architecture-alignment fix.
5. **Should the two admin-provisioning code paths (`create_employee`'s activation flow vs. `assign-credentials`'s immediate-password flow) be unified** into a single, consistently-secure path?

---

## Final Classification

**PEOPLE COMMON ARCHITECTURE STATUS: PARTIAL**

- **Tenant readiness**: 🔵 Strong foundation, now more consistently enforced after this task's fixes — real schema, real migration, real middleware-level resolution, with the two confirmed cross-tenant mutation bugs closed and test-covered. Not "READY" outright because several self-disclosed gaps (plaintext refresh tokens, public profile pictures, OTP brute-force) remain open.
- **Authentication readiness**: 🟡 Partial — real JWT + bcrypt + activation flow, but plaintext/non-rotating refresh tokens and an unrated-limited OTP-verification endpoint are confirmed, unfixed risks.
- **Authorization readiness**: 🟡 Partial — the core RBAC engine is real and well-matched to its own documentation; a handful of admin-intent routes still lack any permission decorator (the two most severe, tenant-crossing ones are now fixed; others remain as internal-visibility gaps, not tenant leaks).
- **API readiness**: 🔵 Foundation only — no formal external contract exists yet, but the internal API surface is clean enough to layer one on later without restructuring.
- **Event readiness**: 🟠 Documented only — no event bus exists, correctly, per this stage's scope.
- **Data-boundary readiness**: 🔵 Strong — nearly every tenant-owned table is correctly scoped; the exceptions found were behavioral (missing query filters), not schema gaps, and the two most severe are now fixed.
- **Deployment readiness**: 🟡 Partial — CI, Docker, and tests are all real and passing (51/51 after this task's additions, frontend build passing, both Docker images building), but two background jobs don't actually run under the documented production deployment path (§13), which is an operational gap, not a code-quality one.

People's tenant/SaaS foundation is genuinely valuable, substantially real work — this task's job was to close the tenant-boundary gaps that evidence showed were actually being violated, not to second-guess or replace the underlying design. It was not thrown away, and it does not need to be.
