# DigiDARA People SaaS Current-State Audit

**Audit date:** 2026-09-03  
**Scope:** Files present in this repository; no live database or deployed environment was inspected.  
**Decision:** **BLOCKER — the application is a single-company system and must not be presented as multi-tenant.** No SaaS migration code should start until the foundation design in the companion documents is approved.

## Rating legend

- **SAFE** — suitable to preserve, though normal regression testing still applies.
- **NEEDS CHANGE** — inadequate for the target SaaS design but can be migrated incrementally.
- **HIGH RISK** — creates a meaningful confidentiality, integrity, availability, or migration risk.
- **BLOCKER** — prevents safe multi-tenant production operation.

## 1. Repository and technology stack

| Area | Repository evidence | Finding |
|---|---|---|
| Frontend | `client/src`, root `package.json`, `vite.config.js` | React 18 + TypeScript + Vite 5, Wouter, TanStack-style query wrapper, Tailwind/Radix UI, Zod present. **SAFE to retain.** |
| Primary backend | `backend/app.py`, `backend/routes/*.py`, `backend/services/*.py` | Flask 3 monolith, blueprint routes, direct SQL through `mysql-connector-python`. This is the backend used by the broad HR feature set. **NEEDS CHANGE**, not replacement. |
| Primary database | `backend/db.py`, `backend/config.py` | MySQL; schema is created and altered imperatively at application startup. No ORM or migration framework. **HIGH RISK.** |
| Secondary backend | `server/server.js`, `server/**` | Legacy/parallel Express + MySQL CRUD/check-in service with a conflicting port and incompatible `employees` schema. It has permissive CORS and no authentication. **BLOCKER if deployed; ownership must be decided.** |
| External attendance source | `backend/services/sync_service.py` | PostgreSQL HikCentral `access_records` is periodically copied into MySQL. **HIGH RISK** because employee IDs are treated as global and missing users receive a shared default password. |
| AI provider | `backend/services/ai_hr_service.py` | Groq-compatible HTTP chat completions using Llama models. The LLM generates SQL that is executed against production MySQL. **BLOCKER for SaaS.** |
| Scheduling | `backend/app.py` | In-process APScheduler: HikCentral every 30 minutes, resignation processing at midnight, WhatsApp attendance report at 11:30 Asia/Kolkata by default. **HIGH RISK** under horizontal scaling and tenant scheduling. |
| Deployment | `.replit`, `restart_servers.bat`, README files | Local/Replit-oriented process startup only. No Docker, IaC, reverse-proxy policy, production WSGI server, CI workflow, or environment promotion model found. **HIGH RISK.** |

The workspace does not contain usable Git metadata, so tracked/untracked history and whether `.env` was ever committed could not be verified. `.gitignore` excludes `.env`, but a populated root `.env` exists in this working copy. Secret values were not copied into this audit.

## 2. Application structure and existing modules

The frontend exposes public marketing/authentication pages, an admin experience, and an employee portal in `client/src/App.tsx`. Implemented backend domains are:

- authentication and credential administration: `backend/routes/auth.py`
- employees/profile pictures: `backend/routes/employees.py`
- attendance summaries and records: `backend/routes/attendance.py`
- live check-in/out and GPS: `backend/routes/checkin.py`
- leave and approval workflow: `backend/routes/leave.py`, `backend/routes/approvals.py`
- two payroll/payment APIs: `backend/routes/payroll.py`, `backend/routes/admin_payroll.py`, `backend/routes/payments.py`
- activity/task tracking: `backend/routes/activity.py`
- documents: `backend/routes/documents.py`
- notifications, announcements, events: `backend/routes/notifications.py`
- company and user settings: `backend/routes/settings.py`
- resignation: `backend/routes/resignation.py`, `backend/services/resignation_service.py`
- HikCentral sync: `backend/routes/sync.py`, `backend/services/sync_service.py`
- email and WhatsApp: `backend/services/mail_service.py`, `backend/services/whatsapp_service.py`
- authenticated HR assistant and public lead chatbot: `backend/routes/chatbot.py`, `backend/services/ai_hr_service.py`

Frontend pages for benefits, assets, loans, several attendance/payroll views, analytics, and reports exist, but some are placeholders or frontend-only. No backend models/routes were found for recruitment, candidates, performance reviews, assets, loans, subscription billing, or formal shift/policy configuration. These must not be described as fully implemented server-side modules.

## 3. Authentication and sessions

`backend/middleware/auth.py` globally checks Bearer JWTs for `/api/*` except a whitelist. `backend/routes/auth.py` uses bcrypt, HS256 access tokens (one hour), opaque refresh tokens (seven days), account status checks on login, and database-backed password-reset records.

Positive controls (**SAFE/NEEDS CHANGE**): bcrypt password hashing; parameterized credential lookup; access expiry; refresh-token storage and single-token logout; inactive account rejection at login; reset response avoids email enumeration; selected auth endpoints are rate limited.

Material findings:

| Finding | Rating | Evidence/impact |
|---|---|---|
| Hard-coded development JWT/Flask secrets | **BLOCKER** | `backend/config.py` supplies predictable fallbacks instead of failing closed in production. |
| No tenant claim or membership lookup | **BLOCKER** | JWT contains user/employee/role identity only. Tenant resolution is impossible. |
| Long-lived raw refresh tokens stored in DB; no rotation/reuse detection | **HIGH RISK** | `refresh_tokens.token` stores bearer material; refresh returns a new access token but not a rotated refresh token. |
| Access token in browser `localStorage` | **HIGH RISK** | `client/src/hooks/use-auth.tsx` and `client/src/lib/fetch-with-auth.ts`; any XSS can steal it. |
| Account status not rechecked per request/refresh consistently | **HIGH RISK** | middleware trusts claims until expiry; suspension does not immediately invalidate access tokens. |
| Password change trusts request `user_id` | **BLOCKER** | `/api/change-password` can target another user if the caller knows their ID and password; identity must come from `g`. |
| Weak reset OTP design | **HIGH RISK** | six-digit OTP from `random`, stored plaintext, token lookup is not tied to an identifier, and verification endpoint is not rate limited. |
| Sensitive auth logging | **HIGH RISK** | login prints JWT payload; SMTP fallback prints full email body including password-reset OTP. |
| No MFA or step-up authentication | **NEEDS CHANGE** | required for platform and tenant privileged roles. |
| No password breach check / consistent policy | **NEEDS CHANGE** | password minima differ between endpoints (6 and 8). |

## 4. Authorization and object ownership

Server-side authorization consists of `require_admin`, which accepts only normalized `Admin`/`Administrator`. All other authenticated routes are effectively available to every active token. The frontend `ProtectedRoute` is a UX-only binary admin/employee check.

There is no permission table, role table, membership model, manager relationship, custom role support, field-level protection, or separate platform administrator. **RBAC is HIGH RISK and insufficient for SaaS.**

Confirmed IDOR/BOLA examples include unaudited access by numeric ID in:

- `GET/PUT /api/employees/<id>` and `GET /api/employees/email/<email>`
- `GET /api/attendance/employee/<emp_id>`
- check-in/out and `GET /api/checkin/today/<employee_id>`
- `GET /api/leave/history/<employee_id>`, stats, and cancellation by leave ID
- `GET /api/admin/payroll/employee/<employee_id>` (despite the URL, no admin decorator)
- all `payments` routes
- activity creation/read/completion by supplied employee/task ID
- document upload/list by supplied employee ID and public filename viewing
- employee/profile picture mutation and public profile-picture access
- resignation self-service accepts/derives identifiers inconsistently
- settings routes accept supplied user IDs; the admin password route identifies an arbitrary admin username

Because no table has a tenant key, even correctly admin-protected list endpoints expose the entire database. **Cross-tenant isolation is a BLOCKER.**

## 5. Company/organization model

`company_profile` is a singleton table accessed with `LIMIT 1`. The frontend also hard-codes DigiDARA identity, INR, Asia/Kolkata assumptions, company email placeholders, branding, office details, and social links (`client/src/pages/company-profile.tsx`, `settings.tsx`, payroll/report pages). GPS behavior is process-global in `backend/config.py`; `BYPASS_GEOFENCING = True` disables a material attendance control.

There is no organization/tenant table, tenant membership, branch, department entity, tenant settings namespace, onboarding state, plan, subscription, entitlement, feature flag, usage ledger, or platform control plane. **BLOCKER.**

## 6. Database inventory and tenancy assessment

All tables are defined in `backend/db.py` unless otherwise noted. Ownership is currently inferred through global user/employee foreign keys; no explicit tenant boundary exists.

| Table/model | Current owner path | Tenant status | Rating and migration risk |
|---|---|---|---|
| `employees` | global row; unique email | tenant-owned but unscoped | **BLOCKER**; parent for nearly every HR record; global email uniqueness may conflict with SaaS identity policy. |
| `users` | optional `employee_id` | identity + implied company | **BLOCKER**; role enum only Admin/Employee; decide global identity vs tenant membership before migration. |
| `employee_credentials` | `employee_id` | duplicate legacy auth | **HIGH RISK**; duplicate password/role state; retire after compatibility migration. |
| `attendance` | `employee_id` | transitively employee-owned | **BLOCKER**; add/backfill tenant and tenant-aware uniqueness/indexes. |
| `employee_checkins` | `employee_id` | transitively employee-owned | **BLOCKER**; GPS data is sensitive and tenant-unscoped. |
| `leave_requests` | `employee_id` | transitively employee-owned | **BLOCKER**; approvals lack tenant/approver permission boundary. |
| `payments` | `employee_id` | transitively employee-owned | **BLOCKER**; overlaps `payroll`; financial retention required. |
| `payroll` | `employee_id` | transitively employee-owned | **BLOCKER**; unique key is `(employee_id, month)`, not tenant-scoped. |
| `activity` | `employee_id` | transitively employee-owned | **BLOCKER**. |
| `employee_documents` | `employee_id` + local filename | transitively employee-owned | **BLOCKER**; private HR files are publicly served by filename. |
| `resignation_requests` | employee + approving employee | tenant-owned | **BLOCKER**; both foreign keys need same-tenant enforcement. |
| `notifications` | optional employee or global role | mixed tenant/global | **HIGH RISK**; `NULL` employee and role broadcast semantics are unsafe without tenant. |
| `user_settings` | `user_id` | user-owned | **NEEDS CHANGE**; tenancy may be transitive, but membership-specific preferences should be explicit. |
| `refresh_tokens` | `user_id` | identity-owned | **HIGH RISK**; hash token, add rotation/session metadata; tenant membership context if sessions are tenant-bound. |
| `password_resets` | `user_id` | identity-owned | **HIGH RISK**; hash token and add attempt/consumption controls. |
| `company_profile` | singleton | intended tenant configuration | **BLOCKER**; convert to one-to-one tenant profile without retaining `LIMIT 1` semantics. |
| `announcements` | global | likely tenant-owned | **BLOCKER**; define platform vs tenant announcements explicitly. |
| `events` | global | likely tenant-owned | **BLOCKER**. |
| `leads` | public `session_id` | platform/public | **NEEDS CHANGE**; keep outside tenant HR data unless attributed to a tenant; consent/retention required. |

Additional migration SQL files cover `employee_checkins` fields and payment tracking, but there is no ordered migration ledger or down migration. Runtime code also performs `SHOW COLUMNS`/`ALTER TABLE`. Concurrent instances could race schema mutation. **HIGH RISK.**

## 7. API/data-access architecture

Blueprint controllers contain validation, business logic, direct SQL, and response mapping. There is no repository/service boundary for most modules. Parameterized SQL is common (**SAFE against basic value injection**), but dynamic column construction occurs in employee/settings flows and must remain allow-listed.

Tenant filters cannot currently be applied centrally. A request-scoped context plus tenant-aware repository/query helpers are required before adding tenant columns to every route. Simply adding `tenant_id` to tables without changing every query would create a false security boundary.

No OpenAPI contract, systematic typed server validation, pagination standard, idempotency key layer, or API version negotiation was found.

## 8. Files and sensitive data

Documents and profile images are stored under the application tree in `backend/uploads`. Sample employee files, including apparent identity/document artifacts, are present in the repository workspace. `documents.py` sanitizes filenames and prevents path escape during deletion, but upload does not validate extension, MIME, magic bytes, size, or malware status. `GET /api/documents/view/<filename>` is explicitly public. Profile images are also public by prefix.

**BLOCKER:** sensitive employee documents must move to private object storage or an equivalent private store with tenant-prefixed keys and authorized streaming/short-lived signed URLs. Existing files require inventory, quarantine, ownership mapping, and controlled migration—not blanket deletion.

Employee bank data, salary, addresses, government-document files, location, and contact details are stored plaintext. Field encryption/tokenization and masking policy are absent. **HIGH RISK.**

## 9. Jobs, caches, queues, notifications, integrations

- APScheduler runs inside `app.py` only when executed as `__main__`. Multiple web instances would duplicate jobs; WSGI startup may run none. Jobs have no tenant iteration, distributed lock, idempotency record, or job audit. **HIGH RISK.**
- No Redis, cache layer, durable queue, search service, vector database, or RAG index was found. Their future key/namespace design must include tenant ID.
- Notifications are synthesized dynamically from global HR tables and admin roles rather than persisted consistently per recipient. **HIGH RISK.**
- HikCentral PostgreSQL sync assumes external `employee_id` equals internal global ID and creates accounts with `password123`. **BLOCKER.** It must map `(tenant_id, integration_id, external_employee_id)` and use invitation/password setup.
- WhatsApp webhook is public; verification exists for GET but POST signature verification was not found. Outbound errors include provider response bodies in application flow. **HIGH RISK.**
- SMTP uses TLS, but a missing configuration logs message bodies/OTP. **HIGH RISK.**

## 10. Existing AI

The authenticated assistant classifies intent, asks an LLM to generate a SQL `SELECT`, runs it through `execute_query`, and asks the model to humanize returned rows. Employee isolation is enforced through prompt instructions plus a substring check for the employee ID. Admins can query all rows. Conversation history arrives from the browser and is not persisted.

This is **BLOCKER** for multi-tenant production because:

- authorization is delegated partly to the model;
- checking whether an employee ID string appears in SQL does not prove correct row filtering;
- there is no tenant predicate, query AST validation, read-only DB principal, row/column allow-list enforcement, result-size limit, sensitive-field policy, entitlement check, prompt-injection boundary, or AI audit receipt;
- raw HR data is sent to an external model without a tenant policy/consent/DPA control;
- no AI conversation/tool execution tables exist despite the target requirements.

Preserve the conversational UI, but disable database-query intent until it is replaced by typed, server-authorized tools.

## 11. Security controls and gaps

Present controls include bcrypt, parameterized SQL in most calls, JWT expiry, restricted Flask CORS defaults, a global in-memory rate limit, generic Flask unhandled-error responses, `secure_filename`, and headers for nosniff/frame/referrer. These are useful but incomplete.

High-priority gaps include tenant isolation, broad object authorization, public HR documents, default credentials, secret fallbacks, no CSP/HSTS/Permissions-Policy, in-memory rate limits, no trusted-proxy policy, no CSRF decision record, unsafe cross-origin legacy Express service, raw error strings returned by many routes, extensive debug/PII logging, no security audit log, no encryption policy, no secret scan, no dependency scan, and no incident/backup/restore procedures.

The public privacy page claims “bank-grade encryption” and strict GDPR/SOC2 adherence, while repository evidence does not substantiate those claims. **HIGH RISK:** legal/product language must be reviewed immediately.

## 12. Tests, migrations, and baseline verification

Only `backend/tests/test_ai_hr_service.py` was found. It is a manual `unittest.mock` script, not a comprehensive pytest suite. There are no API authentication, authorization, tenant isolation, IDOR, database migration, frontend component, end-to-end, integration, or security tests. No CI configuration was found. **BLOCKER for the release definition of done.**

Baseline attempts on 2026-09-03:

- Python tests were **not executed**: system Python is absent and the bundled runtime does not include pytest.
- Frontend build was **not conclusively executed**: direct Vite startup was blocked by filesystem sandbox traversal while loading `vite.config.js`. This is an environment limitation, not evidence of a passing or failing build.
- The first pnpm attempt detected an npm-installed `node_modules`; its staging move was immediately reversed. Source files were not affected.
- Live MySQL migrations were not run because audit scope prohibits mutating an unknown database and no isolated test DB configuration exists.

## 13. Cross-tenant leak surface

Every SQL statement touching a tenant-owned table is a potential leak because the schema has no tenant column. The highest-risk surfaces are lists/analytics/reports, ID-based employee APIs, payroll, documents, notifications, background jobs, the HikCentral sync, and LLM-generated SQL. Exports are primarily generated client-side from already over-broad API data, so fixing only an “export endpoint” would not solve the issue.

## 14. Blockers before implementation

1. Confirm Flask as the sole production backend and retire/quarantine `server/` from deployment.
2. Obtain a sanitized production schema/data profile and deployment topology; repository code may not match live startup-created tables.
3. Decide identity semantics: one global user with memberships versus one user per tenant. The recommended design is global identity plus tenant membership.
4. Define how a tenant is selected at login and whether one user can belong to multiple tenants.
5. Inventory existing documents and sensitive data; remove real personal artifacts from source distribution through a controlled process.
6. Define canonical payroll domain (`payroll` versus `payments`) and retention/legal requirements before changing financial keys.
7. Map HikCentral records to tenants and remove automatic default-password provisioning.
8. Establish an isolated migration/test environment and real schema migration tooling.
9. Approve the temporary disablement/replacement of AI-generated SQL access.
10. Review unsupported security/compliance marketing claims with counsel/product leadership.

## 15. Audit conclusion

The existing React UI and Flask module structure can be evolved incrementally. The correct first engineering milestone is not feature expansion: it is an additive tenant/control-plane schema, request-level tenant context, centralized authorization/data access, private file access, and blocking cross-tenant tests. The companion architecture and migration plan deliberately avoid microservices and preserve current HR behavior while those boundaries are introduced.
