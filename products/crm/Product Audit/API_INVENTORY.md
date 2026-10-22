# DigiDARA AI Powered CRM — API Inventory

Source of truth: every `backend/routes/*.py` file, read in full. All routes are registered
through `backend/app.py::create_app()` except **`routes/education.py`**, which defines a
Blueprint (`bp = Blueprint("education", ...)`) that is **never imported or registered** in
`app.py`'s blueprint list (`app.py` lines 394‑400). Its routes are therefore unreachable in
the running application (404 on any `/api/education/*` path) — see note under "Education".

Auth mechanism for almost all routes: `flask_jwt_extended` bearer JWT, validated by one of the
decorators in `backend/routes/utils.py`:
- `login_required` — valid JWT + active user.
- `admin_required` — valid JWT + active user + `role == "admin"`.
- `permission_required(page_key, action)` — valid JWT + active user + `has_permission()` lookup
  against `backend/permissions.py` (`PERMISSION_PAGES` / `RolePermission` table).

Row-level scoping (which rows a non-admin can see) is a **second, separate layer** implemented
per-module via local `scoped()`/`scoped_query()` helpers (e.g. `routes/leads.py::scoped()`,
`routes/customers.py::scoped()`, `routes/ai_copilot.py::scoped_query()`). Page permission and
row-level scope are enforced independently and consistently in every module that returns
lead/customer/task-shaped data.

Legend for Status column:
- **IMPLEMENTED** — route does real work end‑to‑end (DB + any external call it claims).
- **PARTIALLY IMPLEMENTED** — route works but a piece of its apparent function is missing/faked.
- **STUB** — route exists, returns data, but the "real" part is hardcoded/simulated.
- **DEAD CODE** — route/blueprint is not reachable or not wired into the running app.

---

## auth (`/api/auth`, `backend/routes/auth.py`)

| Method | Path | Purpose | Auth | Authorization | DB models | External service | Status |
|---|---|---|---|---|---|---|---|
| POST | `/api/auth/login` | Login step 1: verify email/login_id + password, branch to OTP or direct token issue | No (public) | login_type admin/staff must match `User.role` | `User`, `LoginOtpChallenge` | `services.whatsapp_service.send_whatsapp_template` (OTP via WhatsApp) | IMPLEMENTED |
| POST | `/api/auth/verify-otp` | Verify 6‑digit OTP, issue JWT pair | No (challenge_id is the credential) | HMAC-compared OTP hash, attempt/expiry limits | `LoginOtpChallenge`, `User` | none | IMPLEMENTED |
| POST | `/api/auth/resend-otp` | Resend OTP with cooldown | No | same challenge validation | `LoginOtpChallenge` | WhatsApp template | IMPLEMENTED |
| POST | `/api/auth/logout` | No-op logout (stateless JWT) | `login_required` | n/a | none | none | STUB (no token blacklist/revocation — client just discards token) |
| GET | `/api/auth/me` | Return current user + permissions | `login_required` | n/a | `User`, `Role`, `RolePermission` | none | IMPLEMENTED |
| POST | `/api/auth/change-password` | Change own password | `login_required` | must know current password | `User` | none | IMPLEMENTED |
| POST | `/api/auth/refresh` | Rotate access+refresh token | `jwt_required(refresh=True)` | session_policy claim check | `User` | none | IMPLEMENTED |

## leads (`/api/leads`, `backend/routes/leads.py`)

| Method | Path | Purpose | Auth | Authorization | DB models | External service | Status |
|---|---|---|---|---|---|---|---|
| GET | `/api/leads/` | List/filter/paginate leads | JWT | `permission_required(leads,view)` + row-scope (`scoped()`: non-admin sees only `assigned_to == self`) | `Lead` | none | IMPLEMENTED |
| GET | `/api/leads/overview` | Category/status counts | JWT | `leads.view` | `Lead` | none | IMPLEMENTED |
| GET | `/api/leads/assignees` | List assignable staff | JWT | `leads.assign` | `User` | none | IMPLEMENTED |
| GET | `/api/leads/duplicates` | Phone/email duplicate groups | JWT | `leads.view` | `Lead` | none | IMPLEMENTED |
| POST | `/api/leads/bulk` | Bulk status/tag/assign/delete | JWT | `leads.update`, extra check for `assign`/`delete` sub-actions | `Lead`, `User` | `services.lead_assignment_service.send_lead_assignment_notification` (WhatsApp) | IMPLEMENTED |
| POST | `/api/leads/` | Create lead | JWT | `leads.create`; assignment requires `leads.assign` or defaults to self | `Lead`, `Customer` (auto-convert if `status=won`) | `send_lead_acknowledgement` (WhatsApp+Email), `send_lead_assignment_notification` (WhatsApp), Groq via `score_and_apply_lead` | IMPLEMENTED |
| GET | `/api/leads/<id>` | Lead detail | JWT | `leads.view` + row-scope | `Lead` | none | IMPLEMENTED |
| GET | `/api/leads/<id>/timeline` | Merge lead+messages+activity | JWT | `leads.view` + row-scope | `Lead`, `MessageLog`, `ActivityLog` | none | IMPLEMENTED |
| PUT | `/api/leads/<id>` | Update lead (incl. status transitions) | JWT | `leads.update`; `won` transition needs `leads.convert`; reassignment needs `leads.assign` | `Lead`, `Customer` | Groq rescoring, WhatsApp assignment notice, `run_lead_workflows` (workflow engine) | IMPLEMENTED |
| DELETE | `/api/leads/<id>` | Delete lead | JWT | `leads.delete` + row-scope | `Lead` | none | IMPLEMENTED |
| POST | `/api/leads/<id>/classify` | Force AI re-score | JWT | `leads.classify` | `Lead` | Groq (`classify_lead`) | IMPLEMENTED |
| POST | `/api/leads/score-all` | Bulk AI re-score open leads | JWT | `leads.classify` | `Lead` | Groq | IMPLEMENTED |
| GET | `/api/leads/pipeline` | Leads grouped by status | JWT | `leads.view` | `Lead` | none | IMPLEMENTED |

## customers (`/api/customers`, `backend/routes/customers.py`)

| Method | Path | Purpose | Auth | Authorization | DB models | External service | Status |
|---|---|---|---|---|---|---|---|
| GET | `/api/customers/` | List/filter/paginate | JWT | `customers.view` + row-scope | `Customer`, `Lead` | none | IMPLEMENTED |
| GET | `/api/customers/overview` | Segment counts | JWT | `customers.view` | `Customer` | none | IMPLEMENTED |
| GET | `/api/customers/export` | CSV export | JWT | `customers.view` | `Customer` | none | IMPLEMENTED |
| POST | `/api/customers/` | Manually create customer from won lead | JWT | `customers.create` | `Customer`, `Lead` | none | IMPLEMENTED |
| GET | `/api/customers/<id>` | Detail | JWT | `customers.view` + row-scope | `Customer` | none | IMPLEMENTED |
| GET | `/api/customers/<id>/360` | Full 360° timeline (messages, tasks, notes, docs, activity, AI-style summary) | JWT | `customers.view` + row-scope | `Customer`, `Lead`, `MessageLog`, `Task`, `ActivityLog`, `CustomerNote`, `CustomerDocument` | none (the "ai_summary" is template-string composition in `customer_summary()`, **not an LLM call**) | PARTIALLY IMPLEMENTED (label says AI, logic is deterministic Python) |
| POST | `/api/customers/<id>/notes` | Add note | JWT | `customers.update` | `CustomerNote` | none | IMPLEMENTED |
| POST | `/api/customers/<id>/documents` | Upload base64 document | JWT | `customers.update` | `CustomerDocument` | none | IMPLEMENTED (base64 blob stored directly in DB `content_base64`, no size cap enforced server-side) |
| GET | `/api/customers/<id>/documents/<doc_id>` | Download document | JWT | `customers.view` | `CustomerDocument` | none | IMPLEMENTED |
| PUT | `/api/customers/<id>` | Update customer | JWT | `customers.update` | `Customer` | none | IMPLEMENTED |
| POST | `/api/customers/<id>/send-review` | Send Google review request | JWT | `customers.send_review` | `Customer`, `MessageLog` | WhatsApp + Email | IMPLEMENTED |
| POST | `/api/customers/<id>/sync-review` | Pull matching Google review by name | JWT | `customers.sync_review` | `Customer` | Google Places Details API (`services.google_reviews_service`) | IMPLEMENTED |
| DELETE | `/api/customers/<id>` | Delete customer | JWT | `customers.delete` | `Customer` | none | IMPLEMENTED |

## tasks (`/api/tasks`, `backend/routes/tasks.py`)

| Method | Path | Purpose | Auth | Authorization | DB models | External service | Status |
|---|---|---|---|---|---|---|---|
| GET | `/api/tasks/` | List/filter (today/upcoming/overdue) | JWT | `tasks.view` + row-scope | `Task` | none | IMPLEMENTED |
| GET | `/api/tasks/calendar` | Date-ranged tasks | JWT | `calendar.view` + row-scope | `Task` | none | IMPLEMENTED |
| POST | `/api/tasks/send-due-reminders` | Batch-send reminders for due tasks | JWT | `calendar.schedule` | `Task`, `Notification`, `MessageLog` | WhatsApp | IMPLEMENTED |
| GET | `/api/tasks/assignees` | Assignable users | JWT | `tasks.view` | `User` | none | IMPLEMENTED |
| POST | `/api/tasks/` | Create task | JWT | `tasks.create`; non-`assign` users forced to self | `Task`, `Notification` | none (assignment notice is in-app `Notification` only) | IMPLEMENTED |
| PUT | `/api/tasks/<id>` | Update task | JWT | `tasks.update` + row-scope; reassignment gated by `tasks.assign` | `Task` | in-app `Notification` on reassignment | IMPLEMENTED |
| DELETE | `/api/tasks/<id>` | Delete task | JWT | `tasks.delete` + row-scope | `Task` | none | IMPLEMENTED |
| POST | `/api/tasks/<id>/complete` | Mark done, spin off recurrence | JWT | `tasks.complete` + row-scope | `Task` | none | PARTIALLY IMPLEMENTED — see note below |
| POST | `/api/tasks/<id>/send-reminder` | Manual single reminder | JWT | `calendar.schedule` | `Task`, `Notification`, `MessageLog` | WhatsApp | IMPLEMENTED |
| POST | `/api/tasks/<id>/send-invite` | Meeting invite | JWT | `calendar.schedule` | `Task`, `MeetingInvite`, `Notification`, `MessageLog` | WhatsApp + Email | IMPLEMENTED |

**Dead code finding:** `routes/tasks.py::create_next_recurrence()` (lines 131‑174) contains
`return next_task` at line 163 followed by 11 lines of **unreachable code** (`whatsapp_body =
task_assignment_message(task, assignee, actor)` etc.) that reference `assignee`/`actor`
variables that do not even exist in that function's scope. The helper function
`task_assignment_message()` (defined line 58) is therefore **never actually invoked** anywhere
in the codebase — grep confirms its only call site is this unreachable block. Net effect: task
**assignment** never sends a WhatsApp message (only an in-app `Notification` row via
`notify_assignment()`), despite a complete message-builder having been written for it.

## campaigns (`/api/campaigns`, `backend/routes/campaigns.py`)

| Method | Path | Purpose | Auth | Authorization | DB models | External service | Status |
|---|---|---|---|---|---|---|---|
| GET | `/api/campaigns/` | List campaigns | JWT | `campaigns.view` | `Campaign` | none | IMPLEMENTED |
| POST | `/api/campaigns/` | Create campaign (draft) | JWT | `campaigns.create` | `Campaign` | none | IMPLEMENTED |
| PUT | `/api/campaigns/<id>` | Update campaign | JWT | `campaigns.update` | `Campaign` | none | IMPLEMENTED |
| POST | `/api/campaigns/<id>/send` | "Send" campaign to audience | JWT | `campaigns.send` | `Campaign`, `Lead`/`Customer`, `MessageLog` | **none** | **STUB / FAKE SEND** — see note |
| POST | `/api/campaigns/<id>/schedule` | Mark campaign scheduled for a future time | JWT | `campaigns.schedule` | `Campaign` | none | STUB — no scheduler ever reads `scheduled_at` (see BACKEND_RAW_NOTES §3) |
| GET | `/api/campaigns/<id>/stats` | Sent/open/reply stats | JWT | `campaigns.view` | `Campaign` | none | STUB (numbers are the fabricated ones from `send()`) |

**Critical finding:** `routes/campaigns.py::send()` (lines 50‑67) never imports or calls
`services.whatsapp_service.send_whatsapp` or `services.email_service.send_email` — the file's
only imports are `Campaign, Customer, Lead, MessageLog` and local `.utils` helpers, no
`services.*` import at all. It builds `MessageLog` rows with the personalized body and sets
`campaign.status = "sent"`, then **fabricates** engagement metrics:
`opened_count = int(sent_count * 0.42)`, `reply_count = int(sent_count * 0.12)`
(lines 63‑64). No WhatsApp/email API is ever called. Every other outbound-message code path in
this codebase (leads, tasks, customers, ai_followups, workflows) does call the real
`send_whatsapp`/`send_email` services — campaigns is the one exception.

## communication (`/api/communication`, `backend/routes/communication.py`)

| Method | Path | Purpose | Auth | Authorization | DB models | External service | Status |
|---|---|---|---|---|---|---|---|
| POST | `/api/communication/quick-send` | Send one message to lead/customer/employee | JWT | `communication.send` + row-scoped recipient lookup | `MessageLog` | WhatsApp (text or template) / Email | IMPLEMENTED |
| POST | `/api/communication/bulk-whatsapp` | Bulk WhatsApp to up to 200 leads/customers | JWT | `communication.send` + row-scope | `MessageLog` | WhatsApp | IMPLEMENTED |
| POST | `/api/communication/sync-whatsapp-leads` | Pull rows from separate `digidara_bot` MySQL DB, upsert as `Lead` | JWT | `leads.create` | `Lead`, `ActivityLog` | direct `pymysql` connection to bot DB (`BOT_DB_*` env) | IMPLEMENTED |
| GET | `/api/communication/customer-recipients` | Recipient picker list | JWT | `communication.view` + row-scope | `Customer` | none | IMPLEMENTED |
| GET | `/api/communication/message-log` | List sent messages | JWT | `communication.view` + row-scope | `MessageLog` | none | IMPLEMENTED |
| GET | `/api/communication/summaries` | List AI thread summaries | JWT | `communication.view` + row-scope | `CommunicationSummary` | none | IMPLEMENTED |
| POST | `/api/communication/summaries` | Generate AI thread summary | JWT | `communication.send` | `CommunicationSummary`, `MessageLog` | Groq (`summarize_communication`, model `llama3-8b-8192` hardcoded) | IMPLEMENTED |
| GET | `/api/communication/whatsapp-sessions` | List raw bot chat sessions | JWT | `communication.view` | none (reads bot DB directly) | `pymysql` to `digidara_bot` | IMPLEMENTED (read-only mirror of bot's own DB) |
| GET | `/api/communication/whatsapp-history/<phone>` | Full chat + summary history for a phone | JWT | `communication.view` | none (bot DB) | `pymysql` to `digidara_bot` | IMPLEMENTED |

## workflows (`/api/workflows`, `backend/routes/workflows.py`)

| Method | Path | Purpose | Auth | Authorization | DB models | External service | Status |
|---|---|---|---|---|---|---|---|
| GET | `/api/workflows/` | List rules | JWT | `workflows.view` | `WorkflowRule` | none | IMPLEMENTED |
| POST | `/api/workflows/` | Create rule | JWT | `workflows.manage` | `WorkflowRule` | none | IMPLEMENTED |
| PUT | `/api/workflows/<id>` | Update rule | JWT | `workflows.manage` | `WorkflowRule` | none | IMPLEMENTED |
| DELETE | `/api/workflows/<id>` | Delete rule (+ its run history) | JWT | `workflows.manage` | `WorkflowRule`, `WorkflowRuleRun` | none | IMPLEMENTED |
| POST | `/api/workflows/<id>/toggle` | Enable/disable rule | JWT | `workflows.manage` | `WorkflowRule` | none | IMPLEMENTED |
| GET | `/api/workflows/<id>/runs` | Paginated execution history | JWT | `workflows.view` | `WorkflowRuleRun` | none | IMPLEMENTED |
| GET | `/api/workflows/assignable-users` | For "assign_to_user" action UI | JWT | `workflows.view` | `User` | none | IMPLEMENTED |

Execution itself is **not** an HTTP route — it happens synchronously inside
`routes/leads.py::update()` via `run_lead_workflows(lead, old_status, lead.status,
current_user())` (see BACKEND_RAW_NOTES §6). This is a real, if narrow (status-change only),
trigger→condition→action engine — not just CRUD storage.

## ai_copilot / AI Chat (`/api/ai-chat`, `backend/routes/ai_copilot.py`; blueprint name `ai_chat`)

| Method | Path | Purpose | Auth | Authorization | DB models | External service | Status |
|---|---|---|---|---|---|---|---|
| GET | `/api/ai-chat/capabilities` | Which data sources this user may query | JWT | `ai_chat.view` | none | none | IMPLEMENTED |
| GET | `/api/ai-chat/history` | Message history (optionally by conversation) | JWT | `ai_chat.view` | `AIInteraction` | none | IMPLEMENTED |
| GET | `/api/ai-chat/conversations` | List conversation threads | JWT | `ai_chat.view` | `AIInteraction` | none | IMPLEMENTED |
| POST | `/api/ai-chat/ask` | Ask a CRM question in natural language | JWT | `ai_chat.ask`; row-scope enforced independently in `scoped_query()`/`staff_scope_exceeded()` | `AIInteraction` + read-only queries over `Lead/Customer/Task/MessageLog/User/Campaign/Notification/WorkflowRule/AIFollowUpHistory` | Groq (2-stage: planner LLM chooses a tool + query, then a second synthesis LLM call rewrites the deterministic Python answer) | IMPLEMENTED — read-only; see BACKEND_RAW_NOTES §2 for full tool inventory |

## ai_followups (`/api/ai-followups`, `backend/routes/ai_followups.py`)

| Method | Path | Purpose | Auth | Authorization | DB models | External service | Status |
|---|---|---|---|---|---|---|---|
| GET | `/api/ai-followups/lead/<id>` | Follow-up history for a lead | JWT | `leads.view` + row-scope | `Lead`, `AIFollowUpHistory` | none | IMPLEMENTED |
| POST | `/api/ai-followups/lead/<id>/pause` | Pause automation for a lead | JWT | `ai_followups.generate` | `Lead`, `AIFollowUpHistory` | none | IMPLEMENTED |
| POST | `/api/ai-followups/lead/<id>/resume` | Resume automation | JWT | `ai_followups.generate` | `Lead` | none | IMPLEMENTED |
| POST | `/api/ai-followups/lead/<id>/generate` | Generate one follow-up message | JWT | `ai_followups.generate` | `Lead`, `AIFollowUpHistory`, `AIFollowUpPromptLog` | Groq (`generate_followup_message`) | IMPLEMENTED |
| POST | `/api/ai-followups/history/<id>/send` | Send a generated/edited message | JWT | `ai_followups.send` | `AIFollowUpHistory`, `MessageLog`, `Lead` | WhatsApp template (fallback to plain text) / Email | IMPLEMENTED |
| POST | `/api/ai-followups/lead/<id>/manual` | Record a manual (human) follow-up | JWT | `ai_followups.generate` | `AIFollowUpHistory`, `Lead` | none | IMPLEMENTED |
| POST | `/api/ai-followups/run` | Manually trigger the due-followup batch job | JWT | `ai_followups.run` | `Lead`, `AIFollowUpHistory`, `AIFollowUpPromptLog`, `MessageLog` | Groq + WhatsApp/Email | IMPLEMENTED — this is the same function (`process_due_followups`) the background scheduler thread in `app.py` calls |
| GET | `/api/ai-followups/workbench` | Dashboard: queue + history + settings | JWT | `ai_followups.view` | `Lead`, `AIFollowUpHistory`, `CompanySettings` | none | IMPLEMENTED |
| GET | `/api/ai-followups/analytics` | Aggregate stats | JWT | `dashboard.view` | `AIFollowUpHistory`, `Lead` | none | PARTIALLY IMPLEMENTED — `response_rate`, `conversion_rate_after_followup`, `average_time_to_conversion_days` are **hardcoded to 0** (lines 404‑406 of `ai_followups.py`), never computed |

## integrations (`/api/integrations`, `backend/routes/integrations.py`)

| Method | Path | Purpose | Auth | Authorization | DB models | External service | Status |
|---|---|---|---|---|---|---|---|
| POST | `/api/integrations/leads` | Inbound webhook: external systems push lead(s) into CRM | **No JWT** — HMAC request signing (`X-CRM-API-Key` + `X-CRM-Timestamp` + `X-CRM-Signature`, 300s clock-skew window) | signature/key verification in `verify_request()`; source allow-list via `INTEGRATION_ALLOWED_SOURCES` | `Lead`, `ActivityLog` | Groq (via `rescore_if_changed`), WhatsApp ack (`send_lead_acknowledgement(..., send_email_copy=False)`) | IMPLEMENTED. Matches exactly the HMAC scheme implemented by `bot_updated.py::push_lead_to_crm()`. |

## settings (`/api/settings`, `backend/routes/settings.py`)

| Method | Path | Purpose | Auth | Authorization | DB models | External service | Status |
|---|---|---|---|---|---|---|---|
| GET | `/api/settings/company` | Public-safe company/AI-followup config | JWT | `settings.view` | `CompanySettings` | none | IMPLEMENTED |
| PUT | `/api/settings/company` | Update company/AI-followup config | JWT | `settings.update` | `CompanySettings` | none | IMPLEMENTED |
| GET | `/api/settings/integrations` | Integration status (configured booleans only) | JWT | `settings.view` | `CompanySettings`, `Integration` | none | IMPLEMENTED |
| PUT | `/api/settings/integrations` | Save WhatsApp/Gmail/Google-review credentials | JWT | `settings.update` | `CompanySettings`, `Integration` | none (just persists creds) | IMPLEMENTED |
| GET | `/api/settings/lead-options` | Course/internship/business dropdown options | JWT (`login_required`) | none beyond login | `CompanySettings` | none | IMPLEMENTED |
| GET | `/api/settings/permissions` | Full role/permission matrix | JWT | `admin_required` | `RolePermission`, `Role`, `User` | none | IMPLEMENTED |
| PUT | `/api/settings/permissions/<role_key>` | Save one role's permissions | JWT | `admin_required` | `RolePermission` | none | IMPLEMENTED |
| PUT | `/api/settings/permissions` | Save all roles' permissions | JWT | `admin_required` | `RolePermission` | none | IMPLEMENTED |

## reports (`/api/reports`, `backend/routes/reports.py`)

All 13 endpoints run **live SQLAlchemy aggregate queries** against `Lead`/`Customer`/`Task`/
`User`/`ActivityLog` — none return hardcoded sample data. All require JWT + `permission_required`
(`reports.view`, `reports.export`, or `dashboard.view`).

| Method | Path | Purpose | DB models | Status |
|---|---|---|---|---|
| GET | `/api/reports/owner-report` | Full business report (pipeline, categories, sources, loss reasons, trend, aging, employee table, prioritized actions) | `Lead`,`Customer`,`Task`,`User` | IMPLEMENTED |
| GET | `/api/reports/owner-overview` | Dashboard summary variant | same | IMPLEMENTED |
| GET | `/api/reports/category-demand` | Lead counts by category | `Lead` | IMPLEMENTED |
| GET | `/api/reports/lost-reasons` | Lost-reason breakdown | `Lead` | IMPLEMENTED |
| GET | `/api/reports/lead-aging` | Aging buckets for open leads | `Lead` | IMPLEMENTED |
| GET | `/api/reports/summary` | Dashboard headline numbers | `Lead`,`Customer`,`Task` | IMPLEMENTED |
| GET | `/api/reports/revenue-by-service` | Revenue by service | `Customer` | IMPLEMENTED |
| GET | `/api/reports/leads-by-source` | Source share | `Lead` | IMPLEMENTED |
| GET | `/api/reports/source-conversions` | Source→conversion→revenue | `Lead`,`Customer` | IMPLEMENTED |
| GET | `/api/reports/pipeline-funnel` | Funnel counts | `Lead` | IMPLEMENTED |
| GET | `/api/reports/employee-performance` | Per-employee stats | `User`,`Lead`,`Task` | IMPLEMENTED |
| GET | `/api/reports/monthly-trend` | 6-month revenue/leads trend | `Customer`,`Lead` | IMPLEMENTED |
| GET | `/api/reports/activity` | Recent activity feed | `ActivityLog` | IMPLEMENTED |
| GET | `/api/reports/export` | CSV export of owner report | (same as owner-report) | IMPLEMENTED |

No AI-generated reports anywhere in this module — purely deterministic SQL aggregation.

## notifications (`/api/notifications`, `backend/routes/notifications.py`)

| Method | Path | Purpose | Auth | Authorization | DB models | Status |
|---|---|---|---|---|---|---|
| GET | `/api/notifications/` | List own notifications | JWT | `notifications.view` | `Notification` | IMPLEMENTED |
| POST | `/api/notifications/<id>/read` | Mark one read | JWT | `notifications.update` | `Notification` | IMPLEMENTED |
| POST | `/api/notifications/read-all` | Mark all read | JWT | `notifications.update` | `Notification` | IMPLEMENTED |

Purely in-app; no push/email delivery of notifications themselves.

## saved_views (`/api/saved-views`, `backend/routes/saved_views.py`)

| Method | Path | Purpose | Auth | Authorization | DB models | Status |
|---|---|---|---|---|---|---|
| GET | `/api/saved-views/` | List own saved filter sets | JWT | `permission_required("leads","view")` (hardcoded, not module-specific despite supporting other modules via `module` param) | `SavedView` | IMPLEMENTED |
| POST | `/api/saved-views/` | Create saved view | JWT | same | `SavedView` | IMPLEMENTED |
| DELETE | `/api/saved-views/<id>` | Delete own saved view | JWT | same, + ownership filter | `SavedView` | IMPLEMENTED |

Note: all three routes gate on the `leads` permission page regardless of the `module` the saved
view is actually for — a minor authorization inconsistency (not a security hole since it's
always scoped to `user_id=current_user().id`, but a user without `leads.view` cannot save views
for other modules they do have access to).

## search (`/api/search`, `backend/routes/search.py`)

| Method | Path | Purpose | Auth | Authorization | DB models | Status |
|---|---|---|---|---|---|---|
| GET | `/api/search/` | Global search across leads/customers/tasks/students | JWT | `dashboard.view` at the route, then each sub-search independently checks its own module permission (`leads.view`, `customers.view`, `tasks.view`, **`education.view`**) | `Lead`,`Customer`,`Task`,`Student` | PARTIALLY IMPLEMENTED — the student branch (`search_students`) checks `has_permission(user, "education", "view")`, but `"education"` is **not a key in `PERMISSION_PAGES`** (see permissions.py), so `has_permission()` always returns `False` for it (page_key not in `PAGE_LOOKUP`). The student/education search silently never returns results, for anyone including admins. |

## employees (`/api/employees`, `backend/routes/employees.py`)

| Method | Path | Purpose | Auth | Authorization | DB models | Status |
|---|---|---|---|---|---|---|
| GET | `/api/employees/` | List all employees | JWT | `employees.view` | `User` | IMPLEMENTED |
| GET | `/api/employees/roles` | List roles + permission pages | JWT | `employees.view` | `Role` | IMPLEMENTED |
| POST | `/api/employees/roles` | Create custom role | JWT | `admin_required` | `Role`, `RolePermission` | IMPLEMENTED |
| PUT | `/api/employees/roles/<key>` | Update role (label/desc/active/permissions) | JWT | `admin_required`; system roles' identity fields locked | `Role`, `RolePermission` | IMPLEMENTED |
| POST | `/api/employees/` | Create employee | JWT | `employees.create`; non-admin can only create `staff` role | `User` | IMPLEMENTED |
| PUT | `/api/employees/<id>` | Update employee | JWT | `employees.update`; self-demotion blocked; last-admin protection | `User` | IMPLEMENTED |
| DELETE | `/api/employees/<id>` | **Hard delete** employee, reassigning/nulling all owned records | JWT | `employees.delete`; self-delete blocked; last-active-admin protection | `User` + cascading updates across `Lead,Customer,Task,Campaign,WorkflowRule,CommunicationSummary,Batch,AIFollowUpHistory,CustomerNote,CustomerDocument,MeetingInvite,ActivityLog,RolePermission,MessageLog,Notification,SavedView,AIInteraction,LoginOtpChallenge` | IMPLEMENTED — genuinely thorough referential cleanup (see `delete_employee_records()`) |

## education (`/api/education`, `backend/routes/education.py`) — **DEAD CODE**

| Method | Path | Purpose | Status |
|---|---|---|---|
| GET | `/api/education/courses` | List courses | **DEAD CODE** |
| POST | `/api/education/courses` | Create course | **DEAD CODE** |
| GET | `/api/education/batches` | List batches | **DEAD CODE** |
| POST | `/api/education/batches` | Create batch | **DEAD CODE** |
| GET | `/api/education/students` | List students | **DEAD CODE** |
| POST | `/api/education/students` | Create student | **DEAD CODE** |
| GET | `/api/education/mentors` | List active users as mentors | **DEAD CODE** |

The blueprint `bp = Blueprint("education", __name__, url_prefix="/api/education")` is fully
implemented (real DB reads/writes against `Course`/`Batch`/`Student`) **but is never registered**
in `backend/app.py`'s `create_app()` blueprint loop (compare the explicit list at app.py:394‑400,
which omits `education_bp` — indeed `education.py` is never even imported in `app.py`). In
addition, `backend/permissions.py::PERMISSION_PAGES` has no `"education"` page key at all, so
even if the blueprint were registered, every route's `@permission_required("education", ...)`
would unconditionally deny access (`has_permission()` returns `False` when `page_key not in
PAGE_LOOKUP`). The `Course`/`Batch`/`Student` models, `seed.py::seed_new_modules()`, and the
`courses`/`batches`/`students` tables in `schema.sql` are all real and get seeded — only the
HTTP surface is unreachable. `routes/search.py::search_students()` also silently no-ops for the
same permission reason (see search table above).

## external_sources (`/api/external-sources`, `backend/routes/external_sources.py`)

| Method | Path | Purpose | Auth | Authorization | DB models | External service | Status |
|---|---|---|---|---|---|---|---|
| POST | `/api/external-sources/sync-website-leads` | Pull rows from a separate marketing-website MySQL DB (`chat_users`, `contact_inquiries` tables) and upsert as `Lead` | JWT | `leads.create` | `Lead`, `ActivityLog` | direct `pymysql` connection using `WEBSITE_DB_*` env vars; requires `WEBSITE_DB_NAME` to be set or raises `RuntimeError` | IMPLEMENTED |

## utils (`backend/routes/utils.py`)

Not a blueprint — a shared helper module (`current_user`, `login_required`, `admin_required`,
`permission_required`, `parse_date`/`parse_datetime`, `update_model`, `log_activity`) imported by
every other route file. No routes of its own.

---

## Cross-cutting note on "AI" labels

Two places in the API surface use the word "AI" for output that is **not actually LLM-generated**:
1. `routes/customers.py::customer_summary()` (feeds `customer_360`'s `"ai_summary"` key) — pure
   Python string templating over DB fields, no Groq call.
2. `routes/ai_followups.py::analytics()` — `response_rate`, `conversion_rate_after_followup`,
   `average_time_to_conversion_days` are literal `0` constants, not computed from `AIFollowUpHistory`.
