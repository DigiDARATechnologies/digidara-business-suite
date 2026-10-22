# DigiDARA AI Powered CRM — Database Inventory

Source: every file in `backend/models/`, cross-checked against `backend/schema.sql` (the
authoritative MySQL DDL — `backend/app.py` refuses to boot against MySQL if any table in
`MYSQL_REQUIRED_TABLES` is missing, see `app.py::validate_mysql_schema()`) and the SQLite
auto-migration helpers in `app.py` (`ensure_*_columns()` functions, used only in local/dev
SQLite mode).

## Tenant/organization scoping — explicitly verified: NOT PRESENT (as of this audit)

> **2026-09 update:** this section, and every scattered "No tenant column"/"No tenant
> scoping" note elsewhere in this file, describes the schema **before** a tenant-isolation
> rollout landed. Every table below now carries a `tenant_id` column (FK to a new `tenants`
> table) and is filtered by it on every query — see `SAAS_READINESS_AUDIT.md`'s update note
> and `backend/migrations/2026091{6,7,8}_*.sql`. Left otherwise unedited as a snapshot of the
> schema at audit time; don't take the per-table "no tenant column" claims below at face value.

No model has an `organization_id`, `tenant_id`, `account_id`, `workspace_id`, or `company_id`
column. The only vestige of any multi-party concept is `Integration.agency_id`
(`backend/models/integration.py` line 17, `INT NULL`), which is used **exclusively** to pick
which stored WhatsApp/Gmail credential row to use (`services/integration_service.py::
configured_agency_id()` reads a single hardcoded `CRM_AGENCY_ID` config value, default `2`,
from `backend/config.py` line 52). It is not a per-request tenant resolver, is not present on
any of `Lead/Customer/Task/User/Campaign/...`, and does not partition any business data — only
which credentials the CRM sends messages from. `schema.sql` line 1022 also has a leftover
`CALL modify_column_if_exists('leads', 'agency_id', 'INT NULL DEFAULT NULL')` compatibility
statement for pre-existing databases, but the `Lead` model (`backend/models/lead.py`) does not
declare an `agency_id` column, so the ORM never reads or writes it even if the column exists
physically — confirms it is dead/legacy, not an active tenancy mechanism. **Conclusion:
single-tenant application**, consistent with the original zero-match grep for
`tenant|organization_id|subscription|stripe|razorpay|billing`.

---

## `users` — `backend/models/user.py`

Purpose: CRM staff/admin accounts (there is no separate "customer login" — customers/leads are
data rows, not authenticated principals).

| Field | Type | Notes |
|---|---|---|
| id | INT UNSIGNED, PK | |
| name | TEXT/VARCHAR(150), NOT NULL | |
| login_id | TEXT/VARCHAR(80), UNIQUE | derived from email local-part at creation (`employees.py::make_login_id`) |
| email | TEXT/VARCHAR(190), UNIQUE, NOT NULL | |
| phone | TEXT/VARCHAR(40) | used for WhatsApp OTP delivery |
| password_hash | TEXT/VARCHAR(255), NOT NULL | **hashed**, see Security below |
| role | TEXT/VARCHAR(30), default `staff` (model default says `employee`, schema default says `staff` — see inconsistency note) | `admin` or `staff` (also legacy alias `employee`, normalized by `permissions.py::ROLE_ALIASES`), or a custom role key created via `POST /api/employees/roles` |
| branch | TEXT/VARCHAR(100) | |
| department | TEXT/VARCHAR(80) | |
| avatar_initials, avatar_color | TEXT | UI only |
| is_active | INTEGER/TINYINT(1), default 1 | soft "disable" flag — not a soft *delete* (deletion is hard, see employees.py) |
| created_at | DATETIME | |
| last_login | DATETIME | set on successful login |
| otp_secret | TEXT/VARCHAR(255) | declared but **unused** — no code reads/writes `otp_secret`; OTP is actually implemented via the separate `login_otp_challenges` table, not TOTP |
| otp_enabled | INTEGER/TINYINT(1), default 1 | gates whether login requires WhatsApp OTP step |

Primary key: `id`. No foreign keys out. Referenced by FK from `leads.assigned_to`,
`customers.assigned_to`, `tasks.assigned_to/created_by`, `campaigns.created_by`,
`workflow_rules.created_by`, `saved_views.user_id`, `ai_interactions.user_id`,
`notifications.user_id`, `login_otp_challenges.user_id` (CASCADE delete), `batches.mentor_id`,
`customer_notes.user_id`, `customer_documents.user_id`, `meeting_invites.user_id`,
`activity_log.user_id`, `ai_followup_history.user_id`.

Sensitive fields: `password_hash` — hashed with `werkzeug.security.generate_password_hash(...,
method="pbkdf2:sha256")` (`models/user.py::set_password`), verified via
`check_password_hash`. **Never stored or logged in plaintext.** `phone`/`email` are PII, stored
in plaintext (no column-level encryption) — normal for a CRM but worth naming.
No tenant scoping field. No soft-delete field (`employees.py::delete_employee()` performs a real
`db.session.delete(user)` after nulling out FKs across ~15 other tables).

## `roles` — `backend/models/role.py`

Purpose: dynamic role catalog (beyond the fixed admin/staff pair) backing the custom-roles
feature. Fields: `id` PK, `key` (unique), `label`, `description`, `is_system` (protects
admin/staff from rename/deactivation), `is_active`, `created_at`. No tenant scope — roles are
global to the single CRM instance.

## `role_permissions` — `backend/models/role_permission.py`

Purpose: per-role, per-page, per-action allow/deny matrix. Fields: `id` PK, `role` (text key,
not an FK to `roles.key` — join is by convention only), `page_key`, `action`, `allowed`
(0/1), `updated_by` (FK-shaped but not declared as FK in the model; `roles.py` schema has no FK
constraint either — a plain `INT UNSIGNED NULL`), `updated_at`. Unique constraint
`(role, page_key, action)`. Populated/repaired at every boot by
`app.py::ensure_role_permissions()` against the static `PERMISSION_PAGES` catalog in
`permissions.py`.

## `leads` — `backend/models/lead.py`

Purpose: the core sales pipeline entity — inbound enquiries for courses/internships/business
services, from creation through won/lost. Every field, all nullable unless noted:

`id` PK · `name` NOT NULL · `phone` NOT NULL · `email` · `company` · `service` NOT NULL ·
`lead_category` (course/internship/business, default `course`) · `qualification` ·
`program_duration` · `course_name` · `internship_name` · `business_name` ·
`business_requirement` · `source` (website/chatbot/whatsapp/email/inperson, default `website`) ·
`tag` (new/hot/warm/cold, default `new`) · `status` (new/contacted/qualified/won/lost/
converted/closed/not_interested, default `new`) · `deal_value` INT default 0 ·
`probability` TINYINT 0‑100 default 10 · `expected_close_date` DATE · `lost_reason` ·
`lost_reason_detail` · `assigned_to` FK→`users.id` (ON DELETE SET NULL) · `notes` ·
`ai_score` INT (0‑100, AI-set) · `ai_reason` · `ai_score_factors` · `ai_scored_at` DATETIME ·
`ai_next_best_action` · `city` · `created_at` · `updated_at` (auto on-update) ·
`last_contacted` DATETIME · `ai_followup_enabled` BOOL default true ·
`ai_followup_paused_reason` · `ai_preferred_channel` · `ai_last_followup_at` ·
`ai_next_followup_at` · `ai_followup_count` INT default 0 · `ai_engagement_score` TINYINT 0‑100
default 0 · `ai_followup_outcome` · `source_system` (e.g. `whatsapp_bot`, `website_chat_users`) ·
`external_id` · `external_created_at`.

Primary key: `id`. Foreign key: `assigned_to → users.id`. Unique constraint:
`(source_system, external_id)` — the de-duplication key used by every ingestion path
(webhook, WhatsApp-bot sync, website sync). No tenant/organization column. No soft-delete
(`DELETE /api/leads/<id>` performs a hard `db.session.delete`). Timestamps: `created_at`,
`updated_at`, `last_contacted`. 10 secondary indexes in `schema.sql` including several
purpose-built composite indexes for the reports module (`idx_leads_report_*`). CHECK
constraints in MySQL enforce the enum-like fields (`lead_category`, `source`, `tag`, `status`,
value ranges for `deal_value`/`probability`/`ai_score`/`ai_engagement_score`).

## `customers` — `backend/models/customer.py`

Purpose: converted (won) leads. `id` PK · `lead_id` FK→`leads.id`, **NOT NULL, UNIQUE**
(ON DELETE RESTRICT — a lead with a customer record cannot be deleted at the DB level, though
the app never actually deletes a `won` lead's row in normal flow) · `name` NOT NULL ·
`phone` NOT NULL · `email` · `company` · `service` NOT NULL · `value` INT default 0 ·
`status` (active/followup/inactive.., default `active`) · `assigned_to` FK→`users.id`
(SET NULL) · `last_contact` DATE · `notes` · `rating` TINYINT 1‑5 · `created_at` ·
`updated_at`. No tenant column, no soft-delete. Every `Customer` row always originates from a
`Lead` — there is no customer-without-a-lead creation path (`create_customer` route enforces
`lead.status == "won"`).

## `customer_notes` — `backend/models/customer_note.py`

`id` PK · `customer_id` FK→`customers.id` CASCADE, NOT NULL · `user_id` FK→`users.id` SET NULL ·
`note` TEXT NOT NULL · `note_type` (general/call/meeting/risk/success, default `general`) ·
`created_at`. No soft-delete, no updated_at (notes are immutable once created).

## `customer_documents` — `backend/models/customer_document.py`

`id` PK · `customer_id` FK CASCADE, NOT NULL · `user_id` FK SET NULL · `file_name` NOT NULL ·
`mime_type` · `file_size` INT default 0 · `content_base64` LONGTEXT **NOT NULL** — the file's raw
bytes stored base64-encoded directly in the row (no external object storage, no server-side
max-size check on this field in `customers.py::add_document()` beyond what the client sends as
`file_size`). `description` · `created_at`. Sensitive: any uploaded document (could be
IDs, contracts, PII) is stored unencrypted in the DB and returned in full when
`GET /api/customers/<id>/documents/<doc_id>` is called by an authorized user.

## `activity_log` — `backend/models/activity.py`

Generic audit trail. `id` PK · `user_id` FK SET NULL · `action` TEXT NOT NULL ·
`entity_type` · `entity_id` · `entity_name` · `meta` (free-text, sometimes JSON-encoded) ·
`created_at`. No tenant scoping (single global log). Written from nearly every mutating route
via `routes/utils.py::log_activity()`.

## `tasks` — `backend/models/task.py`

Purpose: to-dos, meetings, reminders, with self-referential recurrence and dependency chains.
`id` PK · `title` NOT NULL · `notes` · `related_type`/`related_id`/`related_name` (loose
polymorphic link to a lead/customer/employee — no FK constraint, joined by convention) ·
`due_date` DATE · `reminder_at` DATETIME · `recurrence_rule` (`daily`/`weekly`/`monthly`) ·
`recurrence_parent_id` FK→`tasks.id` SET NULL (self-referential) · `recurrence_next_due` DATE ·
`reminder_sent_at` · `meeting_invite_sent_at` · `dependency_task_id` FK→`tasks.id` SET NULL
(self-referential — one task can block another) · `meeting_start`/`meeting_end` DATETIME ·
`meeting_location` · `assigned_to` FK→`users.id` SET NULL · `priority` (Low/Medium/High,
default Medium) · `status` (pending/done, default pending) · `completed_at` · `created_by`
FK→`users.id` SET NULL · `created_at`. No soft-delete, no tenant column.

## `campaigns` — `backend/models/campaign.py`

`id` PK · `name` NOT NULL · `channel` (WhatsApp/Email/Both) NOT NULL · `audience` (free text,
e.g. "Hot leads", "All customers") NOT NULL · `message_body` NOT NULL · `from_name` default
"Digidara Technologies" · `status` (draft/scheduled/sent) · `scheduled_at` DATETIME ·
`sent_at` DATETIME · `sent_count`/`opened_count`/`reply_count` INT, default 0 — **`opened_count`
and `reply_count` are never genuinely measured; they are fabricated as a fixed 42%/12% of
`sent_count` in `routes/campaigns.py::send()`** (see API_INVENTORY.md). `created_by`
FK→`users.id` SET NULL · `created_at`.

## `message_logs` — `backend/models/message_log.py`

The single ledger of every outbound message the system believes it sent (WhatsApp/Email),
across leads, customers, employees, and campaigns. `id` PK · `campaign_id` FK→`campaigns.id`
SET NULL · `recipient_type` (`lead`/`customer`/`employee`) · `recipient_id` (no FK — polymorphic
by `recipient_type`) · `recipient_name` · `channel` · `message_body` · `status`
(sent/failed/skipped) · `template_used` · `sent_at` default now. This is the row created by
`campaigns.py::send()` even though no provider call was actually made — i.e. this table can
contain rows marked `status="sent"` for campaign messages that were never transmitted to
WhatsApp/Gmail (contrast with every other write path, which sets `status` from the real
provider response via `message_status(result)`).

## `communication_summaries` — `backend/models/communication_summary.py`

AI-generated (Groq) or deterministic-fallback thread summaries. `id` PK ·
`recipient_type`/`recipient_id`/`recipient_name` (polymorphic, no FK) · `channel` default
"Mixed" · `summary_text` NOT NULL · `key_points` · `sentiment` default "neutral" ·
`next_action` · `message_count` INT default 0 · `model` (records which LLM/model produced it,
or `deterministic-fallback`) · `created_by` FK→`users.id` SET NULL · `created_at`.

## `meeting_invites` — `backend/models/meeting_invite.py`

`id` PK · `task_id` FK→`tasks.id` CASCADE, NOT NULL · `user_id` FK→`users.id` SET NULL ·
`recipient_name`/`recipient_phone`/`recipient_email` (denormalized snapshot at send time) ·
`channel` default "WhatsApp" · `status` (sent/failed/skipped) · `sent_at` default now.

## `notifications` — `backend/models/notification.py`

In-app notification feed only (no push/SMS delivery of the notification itself). `id` PK ·
`user_id` FK→`users.id` CASCADE · `type` · `title` NOT NULL · `body` · `is_read` TINYINT(1)
default 0 · `created_at`.

## `company_settings` — `backend/models/settings.py`

Singleton row (`id` fixed to `1`, MySQL `CHECK (id = 1)`), holds branding, integration
credentials, and AI-follow-up tuning knobs. Sensitive fields stored **in plaintext** in this
table: `whatsapp_api_token` TEXT, `gmail_app_password` TEXT, `google_review_api_key` TEXT — no
encryption at rest; these are also mirrored into the newer `integrations` table's JSON `config`
column (also plaintext) via `services/integration_service.py`. `settings.py`'s `SECRET_FIELDS`
set (`whatsapp_api_token`, `gmail_app_password`, `google_review_api_key`) is used only to avoid
**overwriting** a saved secret with a blank string on update, not to mask it in transit or at
rest — `GET /api/settings/integrations` does avoid echoing the raw secret back (only booleans
like `secret_configured`), which is good practice, but the DB storage itself is unencrypted.

## `integrations` — `backend/models/integration.py`

Newer, more general integration-credential store (currently used for `whatsapp` and `gmail`
providers, see `services/integration_service.py::PROVIDERS`). `id` PK · `name` VARCHAR(100) ·
`type` VARCHAR(40) NOT NULL · `is_active` BOOL default true · `config` JSON NOT NULL (holds
provider-specific keys — tokens, phone_number_id, smtp settings — **plaintext JSON**) ·
`agency_id` INT NULL (see tenant-scoping note above — this is the closest thing to a "multi
agency" concept in the schema, but it's a config-selector, not tenant isolation of business
data) · `created_at`/`updated_at`. Unique constraint `(agency_id, type)`.

## `saved_views` — `backend/models/saved_view.py`

Per-user saved filter presets. `id` PK · `user_id` FK→`users.id` CASCADE, NOT NULL ·
`module` (e.g. `leads`) NOT NULL · `name` NOT NULL · `filters` JSON-as-text NOT NULL ·
`is_default` BOOL · `created_at`/`updated_at`.

## `courses`, `batches`, `students` — `backend/models/education.py`

A small education/LMS-adjacent module (real tables, real model code, real seed data via
`seed.py::seed_new_modules()`), but its HTTP surface (`routes/education.py`) is **dead code**
(never registered as a blueprint — see API_INVENTORY.md). Fields are straightforward:
`courses(id, name, category, duration, fee, status, description, created_at, updated_at)`;
`batches(id, course_id→courses.id SET NULL, name, mentor_id→users.id SET NULL, start_date,
end_date, schedule, capacity, status, created_at)`; `students(id, name, phone, email,
course_id→courses.id SET NULL, batch_id→batches.id SET NULL, lead_id→leads.id SET NULL, status,
attendance_percent, placement_status, notes, created_at, updated_at)`.

## `ai_interactions` — `backend/models/ai_interaction.py`

Persisted memory for the AI Chat / Copilot feature — this **is** the conversation-history
store referenced in the AI section of BACKEND_RAW_NOTES. `id` PK · `user_id` FK→`users.id`
SET NULL · `conversation_id` VARCHAR(64), indexed (groups messages into threads;
`legacy-<id>` for rows created before the conversation feature existed) ·
`conversation_title` VARCHAR(160) · `prompt` TEXT NOT NULL · `response` TEXT NOT NULL ·
`intent` default "copilot" · `model` (which Groq model answered) · `status`
(success/failure) · `sources` (comma list of CRM modules the answer drew from) ·
`response_format` (`summary`/`table`) · `response_data` JSON (the full structured answer —
metrics, table rows, section text) · `row_count` · `created_at`. Retention is actively
managed: `routes/ai_copilot.py::prune_chat_history()` caps messages-per-conversation
(`AI_CHAT_MAX_MESSAGES_PER_CONVERSATION`, default 50) and total conversations per user
(`AI_CHAT_MAX_CONVERSATIONS`, default 30), deleting the oldest overflow on every `ask()` call.

## `ai_followup_history` / `ai_followup_prompt_logs` — `backend/models/ai_followup.py`

`ai_followup_history`: `id` PK · `lead_id` FK→`leads.id` CASCADE, NOT NULL · `user_id`
FK→`users.id` SET NULL · `channel` default WhatsApp · `message_type` default `follow_up` ·
`generated_message` · `edited_message` · `status`
(generated/sent/failed/skipped/paused/manual) · `delivery_status`
(pending/sent/failed/skipped) · `skip_reason` · `outcome` · `scheduled_for` · `sent_at` ·
`idempotency_key` **NOT NULL, UNIQUE** (`"{lead_id}:{timestamp}:{status}"`, prevents duplicate
follow-up rows for the same scheduling instant) · `created_at`.
`ai_followup_prompt_logs`: `id` PK · `followup_id` FK→`ai_followup_history.id` SET NULL ·
`lead_id` FK→`leads.id` CASCADE, NOT NULL · `model` · `prompt` LONGTEXT NOT NULL (the **full
LLM prompt text is logged**, including lead notes and any prior-message content baked into
context — a PII-in-logs consideration) · `response` LONGTEXT · `status` · `error` ·
`created_at`.

## `workflow_rules` / `workflow_rule_runs` — `backend/models/workflow.py`

`workflow_rules`: `id` PK · `name` NOT NULL · `description` · `entity_type` (`lead`/`task`,
default `lead`) · `trigger_type` (only `status_changed` is implemented — MySQL CHECK constraint
literally restricts it to that one value) · `trigger_config` JSON · `conditions` JSON ·
`actions` JSON NOT NULL · `is_active` TINYINT(1) default 1 · `created_by` FK→`users.id`
SET NULL · `created_at`/`updated_at`. `workflow_rule_runs`: `id` PK · `rule_id`
FK→`workflow_rules.id` CASCADE · `entity_type`/`entity_id` (polymorphic, no FK) · `status`
(success/skipped/error) · `detail` · `created_at`.

## `login_otp_challenges` — `backend/models/login_otp_challenge.py`

`id` VARCHAR(36) PK (UUID) · `user_id` FK→`users.id` **CASCADE** · `otp_hash` VARCHAR(64)/CHAR(64)
NOT NULL — **HMAC-SHA256 digest of the OTP, keyed by `SECRET_KEY`**, never the raw OTP (see
`routes/auth.py::otp_digest()`) · `expires_at` DATETIME NOT NULL, indexed · `attempts` TINYINT
default 0 · `max_attempts` TINYINT default 5 (MySQL CHECK `attempts <= max_attempts`) ·
`last_sent_at` · `send_attempts` SMALLINT default 0 · `delivery_status`
(pending/sending/sent/failed) · `meta_message_id` VARCHAR(190) (WhatsApp message id, for
delivery correlation) · `consumed_at` DATETIME (marks challenge burned/expired) ·
`created_at`. This table is itself the OTP mechanism — there is no `otp_secret` (TOTP-style)
usage anywhere despite `users.otp_secret` existing as a column.

---

## Tables in `schema.sql` with **no corresponding SQLAlchemy model** (dead/legacy schema)

- `support_tickets`, `ticket_history` — full DDL present in `schema.sql` (lines 414‑465) with
  FKs to `customers`/`users`, but there is no `backend/models/*.py` file for either, and no
  route file references them. A comment in `seed.py::seed_new_modules()` even says
  `"# Support tickets removed"`. These tables are pure schema debris from a removed feature —
  they still get created by a fresh `schema.sql` run but nothing in the app ever reads/writes
  them.
- `projects`, `project_updates`, `program_progress_updates`, `program_enrollments` — explicitly
  `DROP TABLE IF EXISTS`'d at the top of `schema.sql` (lines 26‑29), i.e. schema.sql actively
  removes them if present; no model, no route. Confirms another removed feature.

## Sensitive-field summary (all models)

| Field | Table | Handling |
|---|---|---|
| `password_hash` | users | Hashed (`pbkdf2:sha256` via werkzeug) — never plaintext |
| `otp_hash` | login_otp_challenges | HMAC-SHA256 digest, compared with `hmac.compare_digest` (constant-time) |
| `whatsapp_api_token`, `gmail_app_password`, `google_review_api_key` | company_settings | **Plaintext** in DB; not returned by the settings API (only a boolean flag) but not encrypted at rest |
| `config` (JSON: api_key, app_password, etc.) | integrations | **Plaintext** JSON in DB |
| `content_base64` (uploaded documents) | customer_documents | Stored unencrypted, full document bytes in the row |
| `prompt` (LLM prompt incl. lead notes/context) | ai_followup_prompt_logs | Logged verbatim, unencrypted, indefinitely (no retention/pruning job unlike `ai_interactions`) |
| `phone`, `email`, `notes` | leads, customers, users | PII, plaintext (standard for this class of app, noted for completeness) |
