# DigiDARA AI Powered CRM — Backend Raw Notes (Forensic Evidence Dump)

Every file listed in the task brief was opened and read in full (routes, models, services,
`app.py`, `config.py`, `extensions.py`, `permissions.py`, `seed.py`, `run_followups.py`,
`schema.sql`, all 9 files in `backend/migrations/`, all 10 files in `backend/tests/`,
root `bot_updated.py` (2035 lines), both `requirements.txt` files). Claims below cite exact
file paths and function/line names.

---

## 1. Auth & authorization mechanism, end to end

**Signup:** there is no self-service signup. Accounts are created only by an admin (or a
permitted staff member) via `POST /api/employees/` (`backend/routes/employees.py::
create_employee`), which requires `name/phone/email/branch/department/role` + password +
confirm_password (min 8 chars), assigns a `login_id` derived from the email local-part
(`make_login_id`), and hashes the password with `werkzeug.security.generate_password_hash(...,
method="pbkdf2:sha256")` (`backend/models/user.py::User.set_password`).

**Login (2-step, OTP-gated):**
1. `POST /api/auth/login` (`backend/routes/auth.py::login`) — looks up `User` by `email` or
   `login_id` (`or_(User.email == login, User.login_id == login)`, row locked
   `.with_for_update()`), verifies `check_password_hash`, verifies `is_active`, and enforces
   that the chosen `login_type` (admin/staff) matches `user.role`. If `user.otp_enabled` is
   false, tokens are issued immediately (`issue_tokens`). Otherwise a `LoginOtpChallenge` row
   is created, a random 6-digit OTP (`secrets.randbelow(1_000_000)`) is generated, hashed with
   `hmac.new(SECRET_KEY, f"{challenge_id}:{otp}", sha256)` (`otp_digest`), and delivered via
   **WhatsApp template message** (`send_login_otp` → `services.whatsapp_service.
   send_whatsapp_template`, template name configurable, default `staff_login_otp`). The raw
   OTP is never persisted — only its HMAC digest.
2. `POST /api/auth/verify-otp` — compares supplied OTP's digest with
   `hmac.compare_digest` (constant-time), enforces `max_attempts` (default 5) and `expires_at`
   (`LOGIN_OTP_TTL_SECONDS`, default 300s), then calls `issue_tokens()` which mints a JWT
   access token (15 min default, `JWT_ACCESS_TOKEN_MINUTES`) and refresh token (30 min
   default, `JWT_REFRESH_TOKEN_MINUTES`) via `flask_jwt_extended.create_access_token` /
   `create_refresh_token`, both carrying an `additional_claims={"session_policy":
   JWT_SESSION_POLICY}` claim.
3. `POST /api/auth/refresh` (`jwt_required(refresh=True)`) rotates both tokens, but only if
   the refresh token's `session_policy` claim still matches the server's current
   `JWT_SESSION_POLICY` config string — this lets the team invalidate all outstanding refresh
   tokens app-wide by changing one env var, without a token blacklist/store.

**Password reset:** there is **no "forgot password" self-service flow** — only
`POST /api/auth/change-password` (`login_required`, must supply the current password). An
admin/staff-with-permission would have to edit another user's password through... actually
there is no admin "reset another user's password" endpoint either — `PUT /api/employees/<id>`
does not accept a `password` field in its `ALLOWED` list (`["name","phone","role","branch",
"department","avatar_color","is_active"]`). **Finding: there is no way to recover a lost
password for another user through the API as written** — this looks like an operational gap
worth flagging to the product owner, not merely a documentation gap.

**Logout:** `POST /api/auth/logout` is a no-op (`return jsonify({"message": "Logged out"})`) —
stateless JWT, no server-side token revocation/blacklist. A stolen access token remains valid
until its 15-minute expiry.

**Role/permission model:** two layers, both real and consistently applied:
- *Page/action permission* — `backend/permissions.py` defines `PERMISSION_PAGES` (a fixed
  catalog of 15 page keys × their allowed actions, e.g. `leads`: view/create/update/delete/
  assign/convert/classify). `RolePermission` rows (role, page_key, action, allowed) are the
  source of truth, seeded/repaired at every boot by `app.py::ensure_role_permissions()`
  against `STAFF_DEFAULTS`/admin-gets-everything. `has_permission(user, page_key, action)` is
  the single check function, and it is invoked either directly or via the
  `permission_required(page_key, action)` decorator (`routes/utils.py`) on **every** route in
  `auth, leads, customers, tasks, campaigns, communication, notifications, reports, employees,
  settings, search, saved_views, ai_copilot, ai_followups, workflows` — I verified this by
  reading every route in every file; I did not find a single mutating or data-returning route
  in these modules missing a permission decorator, except the intentionally-public
  `POST /api/integrations/leads` webhook (HMAC-authenticated instead) and the
  intentionally-login-only `GET /api/settings/lead-options` (dropdown data, no sensitive
  content). Custom (non-admin/staff) roles created via `POST /api/employees/roles` get the
  same enforcement because `has_permission()`/`serialize_permissions()` look permissions up by
  role key against `RolePermission`, not a hardcoded admin/staff switch.
- *Row-level scope* — a **separate**, per-module `scoped()` / `scoped_query()` helper function
  restricts which rows a non-admin sees, independent of page permission. Examples:
  `routes/leads.py::scoped()` (`Lead.assigned_to == user.id` unless admin),
  `routes/customers.py::scoped()` (same pattern, admin bypass keyed off `has_permission(user,
  "leads", "assign")` rather than `user.role == "admin"` directly — a slightly unusual choice
  but consistent throughout), `routes/tasks.py::scoped()`, `routes/ai_copilot.py::
  scoped_query()` (explicitly documented in its own docstring as "a separate row-level security
  boundary" independent of page permissions — see AI section below for how deliberately this is
  engineered). I did not find any route that returns `Lead`/`Customer`/`Task` rows without
  going through one of these scoping functions.
- **Verdict: consistently applied, not ad hoc.** The pattern (permission decorator + local
  `scoped()` helper) repeats identically across every business-data route file. The one
  meaningful gap found is `routes/saved_views.py`, which hardcodes `permission_required("leads",
  "view")` on all three of its routes even though `SavedView.module` can be any module string —
  a user without `leads.view` cannot save/list views for a module they otherwise have access to.
  Low severity (still ownership-scoped to `user_id`), but an inconsistency, not a hole.

**OTP note:** `users.otp_secret` (TEXT column, `backend/models/user.py`) exists in the schema
but is **never read or written anywhere in the codebase** (confirmed by grep — only appears in
the model definition and `schema.sql`). The actual OTP mechanism is entirely the
`login_otp_challenges` table + WhatsApp delivery described above; `otp_secret` looks like a
leftover from an earlier or alternative (TOTP-style) design that was abandoned. `otp_enabled`
(also on `User`) is the live toggle actually used.

---

## 2. The AI system

Read in full: `routes/ai_copilot.py` (900 lines), `routes/ai_followups.py` (409 lines),
`services/ai_service.py` (222 lines), `services/ai_followup_schedule_service.py` (34 lines),
`models/ai_interaction.py`, `models/ai_followup.py`.

**LLM provider:** Groq, confirmed by `from groq import Groq` (imported inline inside functions
in `ai_copilot.py::llm_json`, `ai_service.py::classify_lead`/`summarize_communication`/
`generate_followup_message`) and by `groq` being a pinned dependency in
`backend/requirements.txt`. API key: `current_app.config["GROQ_API_KEY"]`
(`backend/config.py` line 53, from env `GROQ_API_KEY`, empty by default — when empty, every AI
feature falls back to deterministic non-LLM logic rather than erroring, see below).

**Model names actually used:**
- AI Chat planner + synthesis (`ai_copilot.py`): `current_app.config["GROQ_MODEL"]`, default
  `openai/gpt-oss-120b` (`config.py` line 54‑57 — note this is a **Groq-hosted OpenAI OSS
  model name**, not literally calling OpenAI's API), with a `RETIRED_GROQ_MODELS` remap table
  translating two now-decommissioned Groq model ids
  (`llama-3.3-70b-versatile`→`openai/gpt-oss-120b`, `llama-3.1-8b-instant`→`openai/gpt-oss-20b`)
  and a fallback chain `GROQ_FALLBACK_MODELS` (default `qwen/qwen3.6-27b,openai/gpt-oss-20b`)
  that `llm_json()` walks through on JSON-decode failure or a `model_not_found`/404 response
  (`ai_copilot.py` lines 640‑681).
- Lead scoring (`ai_service.py::classify_lead`): same `GROQ_MODEL` config, default
  `openai/gpt-oss-120b`.
- Communication-thread summaries (`ai_service.py::summarize_communication`): **hardcoded**
  `model = "llama3-8b-8192"` (line 123) — does not use the configurable `GROQ_MODEL`, a minor
  inconsistency (this specific Groq model id may itself be retired/renamed upstream; no remap
  table covers it).
- Follow-up message generation (`ai_service.py::generate_followup_message`): uses
  `CompanySettings.ai_followup_llm_model` if set to something other than the placeholder
  default `"llama3-8b-8192"`, else falls back to `GROQ_MODEL`; if that's also unset, a final
  hardcoded fallback string `"llama-3.3-70b-versatile"` is used as the model name passed to the
  API call (line 170) — this particular literal is one of the two retired ids in
  `RETIRED_GROQ_MODELS` and is **not remapped in this code path** (the remap table is only
  consulted in `ai_copilot.py`/`config.py`, not here), so a fresh install relying purely on
  defaults could call Groq with a decommissioned model id and get an error, silently caught and
  turned into the deterministic `fallback_followup()` text (lines 205‑207).

**System prompts / messages that exist (verbatim locations, not reproduced in full here to
avoid drift — see the source line numbers):**
- `ai_copilot.py::PLANNER_SYSTEM_PROMPT` (lines 29‑42) — instructs the model to pick exactly
  one of a fixed tool-name enum and rewrite the user's question, resolve pronoun references
  from conversation context, and explicitly says "Never invent data, write SQL, modify
  records, or answer the question yourself."
- `ai_copilot.py::ANSWER_SYSTEM_PROMPT` (lines 44‑50) — a second-pass "synthesis" prompt that
  takes the *already-computed, permission-scoped* database observation and asks the model only
  to phrase a concise answer/insights/actions, explicitly forbidding invented numbers/dates and
  forbidding claims of having executed arbitrary SQL.
- `ai_service.py::classify_lead` — inline prompt (lines 82‑93) instructing lead scoring
  strictly from supplied facts, forbidding invented intent.
- `ai_service.py::summarize_communication` — inline prompt (lines 128‑131).
- `ai_service.py::generate_followup_message` — inline prompt (lines 172‑192), explicitly told
  not to expose internal scoring or the phrase "CRM notes", and to vary wording from previous
  follow-ups supplied in context.

**Is there real tool-calling / function-calling to CRM data?** This is a **two-stage
planner→executor pattern implemented in application code, not native LLM function-calling**
(no `tools=[...]` / `tool_choice` parameter is passed to the Groq client anywhere — both calls
in `llm_json()` use plain `chat.completions.create(..., response_format={"type":
"json_object"})`). The LLM's only job is to (a) pick a tool name from a closed enum and rewrite
the query in `planned_database_answer()` (`ai_copilot.py` lines 695‑779), and (b) rephrase the
already-computed answer. **All actual data access is deterministic Python/SQLAlchemy, executed
regardless of what the LLM "wants."** The full list of callable "tools" (exactly the
`AGENT_TOOLS` set, `ai_copilot.py` line 20‑23, dispatched in the `dispatch` dict lines
714‑727), each **read-only** (SELECT/aggregate queries; none create/update/delete anything):

| Tool | Function | What it queries |
|---|---|---|
| `leads` | `lead_answer()` | `Lead` — counts, breakdowns, optional detail table |
| `conversion` | `conversion_answer()` | `Lead` won/lost rates by category |
| `demand` | `demand_answer()` | `Lead` volume by business line |
| `customers` | `customer_answer()` | `Customer` (+`Lead` join for category) |
| `tasks` | `task_answer()` | `Task` |
| `followups` | `followup_answer()` | `Lead` (due follow-ups) + `AIFollowUpHistory` |
| `communications` | `communication_answer()` | `MessageLog` |
| `employees` | via `simple_module_answer(User, ...)` | `User` |
| `campaigns` | via `simple_module_answer(Campaign, ...)` | `Campaign` |
| `notifications` | via `simple_module_answer(Notification, ...)` | `Notification` |
| `workflows` | via `simple_module_answer(WorkflowRule, ...)` | `WorkflowRule` |
| `overview` | `overview_answer()` | `Lead`+`Customer`+`Task` cross-cutting KPIs |

**The AI cannot create/update/delete any CRM record, launch a campaign, or trigger a workflow.**
It is answer/summarize-only. Row-level security is enforced by `scoped_query()`
(`ai_copilot.py` lines 61‑85) independently of what the planner LLM outputs — even if the LLM
hallucinates `scope: "all"` for a staff user, `staff_scope_exceeded()` (lines 135‑149) catches
it and substitutes a fixed "access boundary" refusal message (`staff_boundary_result()`) before
any answer is synthesized; and after dispatch, `unavailable = sorted(used_sources -
authorized)` (line 748) is checked again as a second, independent guard against a
page-permission a user doesn't have. There is **no confirmation/approval gate** because there
is no write action for the AI to gate — the entire design purpose of this being a "planner +
deterministic query + synthesis" pipeline rather than native tool-calling appears to be
specifically to prevent the LLM from ever issuing a write.

**Conversation history/memory:** persisted in `ai_interactions` table
(`models/ai_interaction.py`), keyed by `conversation_id` (UUID hex per new thread) +
`user_id`. `ai_copilot.py::conversation_context()` (lines 684‑692) feeds the last
`AI_CHAT_CONTEXT_MESSAGES` (default 6) prior Q&A pairs from the same conversation back into the
planner prompt's `"conversation"` field so the model can resolve "same", "those", "them", etc.
Retention: `prune_chat_history()` (lines 782‑803) caps 50 messages/conversation and 30
conversations/user by default, deleting the oldest overflow after every `ask()`.

**AI Follow-ups system** (`routes/ai_followups.py`) is a genuinely separate, more consequential
AI feature: it **does** cause outbound WhatsApp/Email sends, but always through the deterministic
CRM message-sending services, and always subject to explicit stop/skip gating before generation
or send:
- `stop_reason()` (lines 64‑77) — hard stops: follow-ups globally disabled (unless test mode),
  automation paused on this lead, lead status in a terminal set, lead already has a `Customer`
  row, lead notes contain an opt-out phrase ("no further communication"/"do not contact"),
  or the per-lead follow-up count has hit `CompanySettings.ai_followup_max_count`.
- `skip_reason()` (lines 80‑104) — soft skip: a recent (<24h) message exists that wasn't sent
  by an automated template (i.e. a human salesperson is already actively engaging), or an open
  task already exists for this lead — both defer to a human.
- Message text is generated by Groq (`generate_followup_message`, real LLM call, with a
  deterministic `fallback_followup()` template if the API key is absent or the call throws),
  stored as `AIFollowUpHistory.generated_message`, and only actually transmitted when
  `send_history()`/`send()` is called (either by a human clicking "send" via
  `POST /api/ai-followups/history/<id>/send`, or automatically inside the scheduler's
  `process_due_followups()` when no human review step is configured) — via the real
  `send_whatsapp_template`/`send_email` provider calls, same as every other outbound path.
  This *is* effectively an "AI-triggered action" (sending a message autonomously via
  `process_due_followups()`), gated only by the stop/skip rules above and by
  `CompanySettings.ai_followups_enabled` — there is **no per-message human approval step**
  required before send when the scheduler runs it; a human approval step only exists if the UI
  workflow chooses to call `generate` then `send` as two separate user actions rather than
  relying on `POST /api/ai-followups/run` / the background scheduler.

---

## 3. Campaigns: creation, scheduling, and whether sending is real

Creation/update/list: plain CRUD (`routes/campaigns.py::create_campaign`/`update`/
`list_campaigns`), storing `name/channel/audience/message_body/from_name/status`.

**"Send" is not real delivery.** `POST /api/campaigns/<id>/send` → `send()`
(`routes/campaigns.py` lines 50‑67) builds the audience via `audience()` (Lead/Customer query
by tag/segment), personalizes `{name}` in the message body, and for each
`(recipient, channel)` pair **only inserts a `MessageLog` row** — it never calls
`services.whatsapp_service.send_whatsapp` or `services.email_service.send_email`; the file's
import list (`from models import Campaign, Customer, Lead, MessageLog` + local `.utils`) proves
no service module is even imported. It then sets `campaign.sent_count = len(rows) *
len(channels)` and **fabricates** `opened_count = int(sent_count * 0.42)` and `reply_count =
int(sent_count * 0.12)` — fixed percentages, not measurements of anything. `GET
/api/campaigns/<id>/stats` simply reads these fabricated numbers back. **Status: STUB / fake
send** — campaigns store rows and *look* sent in the UI, but no WhatsApp/Email API is ever
invoked for a campaign.

**Scheduling is also inert.** `POST /api/campaigns/<id>/schedule` sets `scheduled_at` and
`status="scheduled"` and does nothing else. I searched the entire codebase (`app.py`,
`run_followups.py`, all of `services/`, all of `routes/`) for any code that reads
`Campaign.scheduled_at` back out to actually fire a scheduled campaign — there is none. The
only background scheduler in the whole application is the AI-follow-up one described below,
which has nothing to do with campaigns.

**Is there a scheduler/worker at all?** Yes, exactly one, and it is specific to AI follow-ups,
not campaigns: `app.py::start_local_followup_scheduler()` (lines 429‑455) spins up a daemon
`threading.Thread` that, **only when `AI_FOLLOWUP_TEST_MODE=1`**, loops every
`AI_FOLLOWUP_SCHEDULER_INTERVAL_SECONDS` (default 15s) calling
`routes.ai_followups.process_due_followups(limit=25)` inside a fresh app context. This is
explicitly a **local test-mode convenience**, not a production job runner — there is no
APScheduler, no Celery, no cron entry, and no `schedule` library usage anywhere in `backend/`
(the `schedule` package appears only in `whatsapp_bot_requirements.txt` for the separate
`bot_updated.py` script's own daily-summary timer, unrelated to the CRM). In a normal
(non-test-mode) production deployment, `POST /api/ai-followups/run` must be invoked by an
external cron/scheduler to actually process due follow-ups — `backend/run_followups.py` is a
placeholder script that **does not call the function itself**; it just prints "Use POST
/api/ai-followups/run from an authenticated admin session." (see file, 13 lines) — i.e. the
repo ships no actual production cron trigger for the AI follow-up engine; that is left to
external infrastructure not present in this repo.

---

## 4. WhatsApp integration

**CRM-side provider (`backend/services/whatsapp_service.py`):** real **Meta WhatsApp Cloud
API** — POSTs to `{api_url}/{phone_number_id}/messages` where `api_url` defaults to
`https://graph.facebook.com/v19.0` (`whatsapp_credentials()`), bearer-token authenticated.
Two functions: `send_whatsapp(to, body)` (freeform text message — Meta only allows this within
a 24h customer-service window) and `send_whatsapp_template(to, template_name, language_code,
body_params, url_button_params)` (Meta-approved template messages, used for anything outside
that window — lead acknowledgement, assignment notices, login OTP, AI follow-ups, review
requests). Credentials resolve through a layered fallback: `current_app.config` env value →
`Integration.config` JSON (via `services/integration_service.py::integration_config`) →
`CompanySettings` row — i.e. either env vars or the Settings UI can supply the token.
**Bulk-capable**: `POST /api/communication/bulk-whatsapp` sends to up to 200 recipients in one
call, looping `send_whatsapp()` per recipient (no batching API used by Meta itself, just
sequential HTTP calls). **Templates**: yes, extensively — distinct configurable template names
for lead ack, staff assignment, customer conversion welcome, customer communication, AI
follow-up, and login OTP (`config.py` lines 73‑79). **Webhooks for delivery/replies on the CRM
side**: **none** — `backend/services/whatsapp_service.py` and the wider `backend/` tree contain
no `/webhook` route for WhatsApp; the CRM only ever originates messages and logs the immediate
HTTP response status. Delivery status / replies are not received directly by the CRM app —
that role belongs entirely to the separate `bot_updated.py` process (see below), and even that
only tracks read receipts/errors in logs (`log.warning` on `s.get("errors")`), not by updating
any CRM `MessageLog` row.

**`bot_updated.py` (2035 lines, root of repo) — provider and architecture:** Also the real
**Meta WhatsApp Cloud API** (`graph.facebook.com/v18.0`, `PHONE_NUMBER_ID`/`WHATSAPP_TOKEN`
env vars, `_wa_send()`/`send_wa_template()` functions) — **not** an unofficial library like
whatsapp-web.js/Selenium/pywhatkit, and **not Twilio**. It is a **fully standalone Flask
application** (`app = Flask(__name__)` at line 1671, its own `app.run(host="0.0.0.0",
port=PORT, ...)` at line 2035) with its own webhook (`GET`/`POST /webhook`, lines 1698‑1758),
its own MySQL database (`digidara_bot`, separate from the CRM's `digidara_crm12` — confirmed by
`DB_NAME` default `"digidara_bot"` at line 352 vs. CRM's `config.py::mysql_database_url()`
default `"digidara_crm12"`), and its own admin dashboard routes (`/admin`, `/admin1`,
`/whatsappaichatbot`, `/whatsapp_ai_chatbot`, serving a static `admin.html`, **with no
authentication check at all** — see Security section). **Confirmed NOT wired into the Flask
CRM app**: `backend/app.py` never imports anything from `bot_updated.py`, and `bot_updated.py`
never imports anything from `backend/`. The two integrate only over the network, in two ways:
(1) `backend/routes/communication.py` reads the bot's `digidara_bot.messages`/`summaries`
tables directly via a second `pymysql` connection (`bot_db_connection()`,
`BOT_DB_*` env vars) for the "WhatsApp sessions" / "sync WhatsApp leads" UI features; (2) the
bot actively **pushes** leads into the CRM's `POST /api/integrations/leads` webhook via
`push_lead_to_crm()` (lines 1272‑1387), using the exact same HMAC-SHA256 request-signing scheme
(`X-CRM-API-Key`/`X-CRM-Timestamp`/`X-CRM-Signature`) that `backend/routes/integrations.py::
verify_request()` checks — i.e. this push path is genuinely implemented and matched on both
ends, not just named the same. It is a **parallel, network-integrated system**, not dead code,
but it is architecturally and operationally a separate deployable (own port, own DB, own AI
provider) from the Flask CRM backend.

Its own LLM: **OpenAI GPT-4o** is primary (`call_openai()`, `OPENAI_MODEL = "gpt-4o"`,
`OPENAI_API_KEY` env), with a **local Ollama** instance (`llama3.2:3b` by default) as fallback
if OpenAI is unset or the call fails (`call_llm()` lines 730‑738) — this is a **different AI
provider from the CRM's Groq**, confirmed by imports (`http.client` raw HTTPS calls to
`api.openai.com`, no `groq` import in this file) and by the docstring at the top of the file
("LLM: OpenAI GPT-4o (primary); local Ollama if OpenAI fails / no key"). It also independently
classifies leads (`classify_lead()`, keyword-based Hot/Warm/Cold heuristic, lines 601‑616 — a
different, simpler algorithm than the CRM's Groq-based `services/ai_service.py::classify_lead`,
despite the identical function name) and can summarize a day's chat + push a formatted daily
digest via WhatsApp template to a configured owner/operations number list at a scheduled time
using the `schedule` library (`schedule.every().day.at(...)`, lines 1626‑1632).

**Webhook signature verification (Meta→bot)**: the bot verifies only `hub.verify_token` on the
`GET /webhook` handshake (`verify()`, line 1699‑1708); the `POST /webhook` receiver (line
1710‑1758) does **not** verify Meta's `X-Hub-Signature-256` HMAC header on inbound message
payloads at all — anyone who can reach the endpoint and knows/guesses the URL can POST a
forged WhatsApp-shaped payload and it will be processed as if from Meta (mitigated somewhat by
`claim_inbound_message()` de-duplication by message id, but that is not authentication).

---

## 5. Email

`backend/services/email_service.py` — real **SMTP** via Python's stdlib `smtplib` (not a
transactional-email provider API like SendGrid/SES). `email_credentials()` resolves host/user/
password/port/TLS from `current_app.config` (`SMTP_HOST`/`SMTP_USER`/`SMTP_PASS`, defaulting to
`smtp.gmail.com`:587) → `Integration.config` (`gmail` provider) → `CompanySettings.gmail_address`
/`gmail_app_password`. `send_email(to, subject, html)` builds a `MIMEMultipart("alternative")`
with an HTML part, opens `smtplib.SMTP(host, port)`, `starttls()` if configured, `login()`,
`sendmail()`. Real integration, not a stub — used for lead acknowledgement copies, customer
welcome, review requests, follow-up emails, meeting invites, and workflow `send_email` actions.
Gracefully returns `{"ok": False, "skipped": True, ...}` rather than raising when credentials
are missing, so the calling route never 500s just because email isn't configured.

---

## 6. Workflows/automation — real executor, not just storage

`services/workflow_service.py::run_lead_workflows(lead, old_status, new_status, actor_user)` is
called synchronously from **exactly one place**: `routes/leads.py::update()` (line 387), i.e.
every time a lead is updated via `PUT /api/leads/<id>`, after the new status is applied. This
**is** a real trigger→condition→action engine, narrow in trigger scope:

- **Trigger**: only `entity_type="lead"`, `trigger_type="status_changed"` (the MySQL schema
  literally CHECK-constrains `trigger_type` to that single value — `chk_workflow_rules_trigger`
  in `schema.sql`). `trigger_matches()` fires when `old_status != new_status` and the rule's
  configured `to_status` is `"any"`/empty or equals the new status.
- **Condition**: `conditions_match()` supports exact-match or `"contains:<substring>"` matching
  against any `Lead` field by name, read via JSON stored in `WorkflowRule.conditions`.
- **Action**: `execute_action()` supports exactly four action types, each doing real work:
  `assign_to_user` (mutates `lead.assigned_to`), `create_notification` (inserts a `Notification`
  row, template-rendered via `render_template()` which does `{field}`-style substitution from
  the lead's `to_dict()`), `send_whatsapp` (real `services.whatsapp_service.send_whatsapp` call
  + `MessageLog` row), `send_email` (real SMTP send + `MessageLog` row). Any other action type
  raises `ValueError(f"Unsupported workflow action: {action_type}")`.
- Every rule evaluation is recorded to `WorkflowRuleRun` (`success`/`skipped`/`error` +
  `detail`), and a `workflow_rule_executed` row is written to `ActivityLog`.
- **No time-based/scheduled triggers, no other entity types beyond `lead`, and no execution
  path outside the single `leads.py::update()` call site** — a workflow rule targeting
  `entity_type="task"` is representable in the DB/model (CHECK allows `'lead'` or `'task'`) but
  I found **no code path that ever calls `run_lead_workflows` (or any equivalent) for a task**,
  so task-entity workflow rules are effectively **DEAD** despite being schema/model-legal.

**Verdict: PARTIALLY IMPLEMENTED as a genuine automation engine** — real trigger/condition/
action execution for the one supported case (lead status change), not merely CRUD storage of
definitions; but narrower than the schema suggests it could be (`task` entity type unused).

---

## 7. Lead scoring / assignment / acknowledgement services

**Lead scoring (`services/lead_scoring_service.py` + `services/ai_service.py`)** — real,
two-tier: `ai_service.py::lead_scoring_context()` is a deterministic point-based algorithm
(source quality, phone/email presence, note length, deal value, pipeline stage, message
volume, delivered-message count, open-task penalty — all with named, inspectable weights) that
always runs as the fallback/baseline. `classify_lead()` then tries a real Groq call (prompt
described in §2) and **overlays** the LLM's tag/score/reason on top of the deterministic
`fallback` if the API key is present and the call succeeds; on any exception it silently
returns the deterministic fallback. `lead_scoring_service.py::score_and_apply_lead()` persists
`tag/ai_score/ai_reason/ai_score_factors/ai_next_best_action/ai_scored_at` on the `Lead` row,
counting real `MessageLog` and open `Task` rows for the lead as scoring inputs.
`rescore_if_changed()` compares a signature tuple of scoring-relevant fields
(`lead_scoring_signature()`) before/after a mutation and only re-scores when something material
changed (or `force=True` for new/synced leads) — this is invoked from every lead-creation/
ingestion path (`routes/leads.py`, `routes/integrations.py`, `routes/external_sources.py`,
`routes/communication.py::upsert_whatsapp_lead`). **Not a stub — a real, explainable scoring
algorithm with an optional LLM overlay**, not a constant.

**Lead assignment (`services/lead_assignment_service.py`)** — not an auto-assignment
*algorithm* (there's no round-robin/load-balancing logic to discover here); it is purely the
**notification** side of assignment: `send_lead_assignment_notification(lead, staff)` builds a
message and sends a real WhatsApp template to the assigned staff member, logging a
`MessageLog` row. The actual *decision* of who gets assigned is made by the caller
(`routes/leads.py`: an admin explicitly picks `assigned_to`, or a staff creator is
auto-assigned to themselves) — there is no separate "smart assignment" service; the module name
is slightly misleading relative to what it contains.

**Lead acknowledgement (`services/lead_acknowledgement_service.py`)** — real: composes a
category-specific (course/internship/business) welcome/acknowledgement message,
sends a WhatsApp template (with graceful fallback to freeform text if the template send fails
and isn't merely "skipped" due to missing config) and, optionally, an email copy, logging
`MessageLog` rows for both channels. Used for both new-lead acknowledgement
(`send_lead_acknowledgement`) and won-lead customer-conversion welcome
(`send_customer_conversion_welcome`).

**Lost-reason service (`services/lost_reason_service.py`)** — real: canonicalizes free-text
lost reasons into a fixed 8-category taxonomy via exact match then keyword-group matching
(`canonical_lost_reason`), and `validate_lost_reason()` enforces that a `lost` status requires a
reason (with a required free-text detail when the category is "Other"). Consistently invoked
from lead create/update/bulk-update.

---

## 8. Integrations inventory (routes/integrations.py, services/integration_service.py,
google_reviews_service.py, external_sources.py)

Third-party integrations **actually implemented with working code** (not merely named):

1. **Meta WhatsApp Cloud API** — outbound (send text/template) and inbound-lead webhook (CRM
   side, HMAC-authenticated `POST /api/integrations/leads`), see §4.
2. **Gmail SMTP** — outbound email, see §5.
3. **Google Places API (Place Details)** — `services/google_reviews_service.py::
   find_customer_review()` calls `https://maps.googleapis.com/maps/api/place/details/json`
   with a configured `place_id`/`api_key`, fetches `reviews`/`rating`/`user_ratings_total`, and
   fuzzy name-matches (`_match_name`) a customer to a specific review. Real, working
   integration (`GET`/`POST /api/customers/<id>/sync-review`, `/send-review`).
4. **Groq (LLM)** — see §2/§7.
5. **A separate "WhatsApp bot" MySQL database** (`digidara_bot`) — read directly via `pymysql`
   for chat-session mirroring (`routes/communication.py`), and the bot pushes leads back via
   the HMAC webhook (§4). This is a real, working data integration between two systems in this
   repo, not a third-party API.
6. **A separate marketing-website MySQL database** — `routes/external_sources.py::
   sync_website_leads()` connects via `pymysql` (`WEBSITE_DB_*` env vars, requires
   `WEBSITE_DB_NAME`), introspects two named tables (`chat_users`, `contact_inquiries`) with
   `SHOW COLUMNS`, heuristically maps loosely-named columns (many alias candidates per field,
   e.g. phone could be `phone`/`mobile`/`phone_number`/... ) into `Lead` rows via
   `map_website_lead()`, de-duplicating by a constructed `external_id`. Real, working, if
   fairly defensive/heuristic integration.
7. **Generic outbound webhook receiver framework** — `routes/integrations.py` is designed so
   any external system (not just the bot) can push leads in with the same signed-request
   contract, gated by `INTEGRATION_ALLOWED_SOURCES` (default `whatsapp,chatbot,website,
   google_form` — note "google_form" is allow-listed and has a source-system default mapping,
   `SOURCE_SYSTEM_DEFAULTS = {"google_form": "website"}`, but I found **no code that itself
   calls out to Google Forms/Sheets** — this is purely a receiving contract that a Google Form
   → Apps Script → webhook pipeline could target from outside this repo; there is a
   corresponding test, `tests/test_google_form_lead_integration.py`, confirming this specific
   `source_system` value is exercised in tests as an inbound payload shape, not as an outbound
   Google API call).

**Named but not implemented:** nothing else. No Stripe/Razorpay/payment gateway, no Slack, no
Zoom, no calendar-sync (Google Calendar/Outlook) despite `MeetingInvite` existing — meeting
invites are WhatsApp/Email messages with a location string, not real calendar events.

---

## 9. Reports/analytics — real DB queries, not hardcoded

All 14 endpoints in `routes/reports.py` (see API_INVENTORY.md for the full list) execute live
SQLAlchemy aggregate queries (`func.count`, `func.sum`, `case()` expressions, grouped/period
queries) against `Lead`/`Customer`/`Task`/`User`/`ActivityLog`. I read every function body
(`owner_report_data`, `owner_overview`, `category_demand`, `lost_reasons`, `lead_aging`,
`summary`, `revenue_by_service`, `leads_by_source`, `source_conversions`, `pipeline_funnel`,
`employee_performance`, `monthly_trend`, `activity`, `export_reports`) and found no hardcoded
sample arrays anywhere — every number is computed at request time from the current database
state. There is **no AI-generated content** in this module (no Groq/LLM call anywhere in
`reports.py`) — the "prioritized actions" list in `owner_report_data()` (lines 158‑170) is
rule-based Python (`if overdue_tasks: actions.append(...)`), not model-generated text, despite
reading like advisory copy.

---

## 10. Notifications, tasks, saved_views, search, settings, education, employees — one paragraph each

**Notifications** — real, in-app only. `Notification` rows are created by several other
modules (task assignment, task reminders, meeting invites, workflow `create_notification`
action) and surfaced via `GET /api/notifications/` with unread filtering and mark-read/mark-all
endpoints (`routes/notifications.py`). There is no push notification, SMS, or email delivery of
the notification itself — it exists purely inside the CRM UI's bell icon. A small link-resolver
(`notification_href`) tries to regex-extract a lead/customer name from a workflow notification's
text and deep-link to it — clever but fragile (string-matching on notification body text).

**Tasks** — real CRUD, real calendar view, real recurrence (daily/weekly/monthly, spins off a
`next_task` row on completion with shifted dates), real dependency blocking (`complete()`
refuses to close a task whose `dependency_task` isn't done), and real reminder/meeting-invite
sending via WhatsApp+Email (`send_task_reminder`, `send_meeting_invite`). One confirmed defect:
task-assignment WhatsApp notification is dead code (see API_INVENTORY.md tasks section) — only
an in-app `Notification` is created on assignment, not a WhatsApp message, despite a
purpose-built message-composer function existing for it.

**Saved views** — real, minimal (per-user named filter presets stored as JSON text), no AI, no
external calls. The only issue is the fixed `leads`-permission gate noted in §1/API_INVENTORY.

**Search** — real for leads/customers/tasks (permission + row-scoped queries against live
tables, `ILIKE` substring matching, capped at 5 results per module). The student/education
branch is present in code but permanently returns nothing because of the missing `"education"`
permission page key (§ Education below) — confirmed a real, if narrow, bug rather than an
intentional restriction, since nothing in `permissions.py` documents `education` as
intentionally unsupported.

**Settings** — real: company profile fields, AI-follow-up tuning (intervals, business hours,
working days, max count, model name — all validated server-side with sensible bounds in
`validate_company_update`), and integration credential management (WhatsApp/Gmail/Google
Reviews) that writes to both the legacy `CompanySettings` columns and the newer `Integration`
JSON-config table for backward/forward compatibility. Also hosts the full role/permission
management UI backend (`GET`/`PUT /api/settings/permissions...`, admin-only).

**Education** — the underlying feature (courses/batches/students CRUD, seeded demo data) is
fully coded and modeled, but its entire HTTP surface is unreachable — see API_INVENTORY.md
"education" section for the exact evidence (`app.py` blueprint list omission +
`permissions.py` missing page key). This is the single clearest example in the codebase of a
feature that "looks named/implemented" but isn't wired up, exactly the pattern the audit brief
asked to specifically watch for.

**Employees** — real and notably thorough on the deletion path: `DELETE /api/employees/<id>`
performs a genuine hard delete (not a soft-delete/deactivation) after
`delete_employee_records()` walks and nulls/reassigns foreign keys across roughly 15 other
tables (leads, customers, tasks, campaigns, workflow rules, communication summaries, batches,
AI follow-up history, customer notes/documents, meeting invites, activity log, role
permissions) and hard-deletes purely-personal rows (message logs addressed to them as an
employee, notifications, saved views, AI interactions, OTP challenges) — confirmed by
`tests/test_employee_deletion.py`. Custom role creation/permission editing is also real,
backed by the same `RolePermission` table the login-time permission check reads.

---

## 11. Security observations

**Hardcoded secrets/weak defaults (values truncated per audit instructions):**
- `backend/config.py:25‑26` — `SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret")` and
  `JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "dev-jwt-secret")` — if these env vars are
  unset in a real deployment, the JWT signing key and Flask secret key are the literal strings
  `dev-secret`/`dev-jwt-secret`, publicly visible in this source file. Anyone who can read the
  repo can forge valid JWTs for any user id against a misconfigured deployment.
- `bot_updated.py:45‑46,61` — `WHATSAPP_TOKEN` default placeholder `"YOUR_PERMANENT_TOKEN_HERE"`
  (harmless — an obvious placeholder), `VERIFY_TOKEN` default `"digidara_webhook_2026"`, and
  `SUMMARY_SECRET` default `"digidara123"` — the latter two are **not** obvious placeholders and
  would silently "work" if left unset, i.e. a deployment could go live with a guessable
  webhook-verify token and a guessable admin-endpoint shared secret.
- `bot_updated.py:351` — `"password": os.getenv("DB_PASSWORD", "Digid***23")` (truncated) — a
  real-looking hardcoded MySQL password fallback for the bot's own DB connection.
- `bot_updated.py:52,55` — `OWNER_NUMBER` default `"919500406945"` — a real-looking phone
  number hardcoded as a fallback recipient for owner alerts; low severity (a phone number, not
  a credential) but worth naming since it means a misconfigured deployment silently texts a
  specific third party.

**Shared-secret admin endpoints in `bot_updated.py`** — `/send-summary`, `/stats`,
`/api/chats`, `/api/chats/download`, `/api/upload-knowledge`, `/api/knowledge-status` are all
gated by a single `?secret=SUMMARY_SECRET` **query-string** comparison
(`request.args.get("secret") != SUMMARY_SECRET`) — using plain `!=` rather than
`hmac.compare_digest` (timing-attack surface, low practical risk here) and passing the secret
in the URL (gets written to web server / proxy access logs). `/admin`, `/admin1`,
`/whatsappaichatbot`, `/whatsapp_ai_chatbot` (serving `admin.html`) have **no auth check at
all** — anyone who finds the URL can load the admin UI shell (though its data-fetching calls
presumably still need the secret).

**CORS:** `backend/app.py::create_app()` (lines 386‑392) builds an explicit allow-list —
`http://localhost:5173`/`http://127.0.0.1:5173` plus whatever is in the `CORS_ORIGINS` env var
(comma-separated, trailing slash stripped) — applied only to `/api/*`. Not a wildcard `*`, a
reasonable configuration, contingent on the deployer actually setting `CORS_ORIGINS` correctly
in production.

**SQL injection risk:** the application is overwhelmingly SQLAlchemy ORM/Core query-builder
based (`.filter()`, `.filter_by()`, `db.session.query()`), which parameterizes automatically. I
found two categories of raw SQL: (1) `app.py`'s startup migration helpers (`text("ALTER TABLE
... ADD COLUMN ...")` etc.) — these interpolate **fixed, hardcoded** column names/types from a
Python dict literal, not user input, so not injectable; (2) `pymysql` raw cursors in
`routes/communication.py::bot_db_connection`/`bot_rows`/`whatsapp_history`, and
`routes/external_sources.py::fetch_table_rows`/`table_columns` — all parameterized with `%s`
placeholders for values; the only string-interpolated pieces are **table/column names**
(`f"SELECT * FROM \`{table_name}\` ..."` in `external_sources.py::fetch_table_rows`, and
`f"ALTER TABLE role_permissions ADD COLUMN {name} {kind}"`-style statements in `app.py`), and in
`external_sources.py` those table/column names come from `SHOW COLUMNS FROM` introspection
against a fixed `WEBSITE_TABLES` dict (`chat_users`, `contact_inquiries`), not from any HTTP
request parameter — **no user-controllable SQL injection point found**.

**Input validation:** generally present but inconsistent in strictness. Strong examples:
`settings.py::validate_company_update` (regex-validated email, bounded integer ranges, bounded
option-list sizes), `lost_reason_service.py::validate_lost_reason` (enforced required-detail
rule), `integrations.py::normalize_payload` (source allow-list, phone-required). Weaker
examples: `customers.py::add_document` accepts `content_base64`/`file_size` with **no
server-side maximum size check** (a client could upload an arbitrarily large document into a
`LONGTEXT` column); most `update_model()`-based PUT/POST endpoints simply assign whatever
`ALLOWED` field the client sends without type/format validation beyond what SQLAlchemy's column
type coerces (e.g. free-text `channel`/`audience` on campaigns).

**Rate limiting:** **NOT FOUND** anywhere in `backend/` — no `flask-limiter` dependency, no
custom rate-limiting middleware/decorator. Login (`/api/auth/login`), OTP verify
(`/api/auth/verify-otp`), and every other endpoint are unthrottled beyond the OTP module's own
attempt/resend counters (`LOGIN_OTP_MAX_ATTEMPTS`=5, `LOGIN_OTP_RESEND_SECONDS`=60 — these are
OTP-specific anti-brute-force controls, not general API rate limiting). A determined attacker
could brute-force login passwords at unlimited request rate (subject only to `is_active`/lockout
logic, of which there is none beyond disabling the account manually).

**Webhook signature verification:** **present** on the CRM's inbound lead webhook
(`routes/integrations.py::verify_request()` — HMAC-SHA256 over `timestamp + "." + body`, API
key compared with `hmac.compare_digest`, ±300s clock-skew window) — this is solid. **Absent**
on `bot_updated.py`'s inbound Meta WhatsApp webhook (`POST /webhook` does not check Meta's
`X-Hub-Signature-256` header — see §4).

**File upload handling:** `customers.py::add_document` — client-supplied base64 content stored
directly in MySQL, no virus/type scanning, no size cap enforced server-side (`file_size` is a
trusted client-reported integer, not verified against `len(content_base64)`).
`bot_updated.py::upload_knowledge()` — accepts `.txt`/`.pdf`/`.docx`, extracts text (via
`pypdf`/`python-docx`), truncates to 8000 chars, and — notably — **feeds the raw extracted text
into an LLM prompt and writes the LLM's output directly to `knowledge.txt` on disk**, which then
becomes the chatbot's entire knowledge base (full replace, not merge) — a prompt-injection
surface if an attacker who has the shared secret uploads a crafted document, though this
endpoint is already behind the `SUMMARY_SECRET` gate.

**Logging of sensitive data:** `ai_followup_prompt_logs.prompt`/`response` (LONGTEXT, no
retention/pruning job, unlike `ai_interactions` which is actively pruned) stores full LLM
prompts including lead notes and conversation context indefinitely. `bot_updated.py` logs
message bodies and phone numbers to its Python logger at INFO level extensively (`log.info(f"📩
From: {phone} | Type: {mtype}")`, `log.info(f'💬 Received: "{text}"')`) — normal for
operational debugging but means customer message content lands in log files/stdout without
redaction.

---

## 12. Explicit confirm/deny checklist

- **Multi-tenancy**: **NOT FOUND.** No `tenant_id`/`organization_id`/`workspace_id`/
  `account_id` column on any model. See DATABASE_INVENTORY.md's dedicated section — the only
  near-miss is `Integration.agency_id`, a single-value config selector for which credential
  record to use, not a data-isolation/tenancy mechanism, and not present on any business-data
  table (`leads`, `customers`, `users`, etc.).
- **Organizations**: **NOT FOUND** as a first-class entity/table. `CompanySettings` is a
  singleton row (`id` pinned to 1 via a MySQL `CHECK` constraint) representing the one company
  running this CRM instance, not a multi-org concept.
- **Subscriptions/billing**: **NOT FOUND.** No subscription/plan/billing table, no billing
  route, no billing-related field on `User`/`CompanySettings`.
- **Payment provider (Stripe/Razorpay/etc.)**: **NOT FOUND.** No provider SDK in
  `requirements.txt`, no payment route, no webhook for payment events. (`Lead.deal_value`/
  `Customer.value` are plain integers representing deal size for reporting — not a payments
  integration.)
- **Usage limits / plan enforcement / feature gating**: **NOT FOUND** as a plan-based concept.
  The closest things are fixed, global operational caps unrelated to billing plans:
  `AI_CHAT_MAX_CONVERSATIONS`/`AI_CHAT_MAX_MESSAGES_PER_CONVERSATION` (chat history retention,
  §2) and the role/permission system (§1) — neither is a monetized feature gate.
- **Admin/super-admin panel**: A conventional **admin role** exists (`role == "admin"`, or any
  custom role granted full permissions) with admin-only endpoints (`admin_required` decorator:
  role management, all-role permission editing) — this is standard RBAC, not a distinct
  "super-admin"/platform-operator panel above the single tenant. `bot_updated.py` additionally
  ships its own separate, weakly-protected "admin" web UI (`/admin`, see §11) for the WhatsApp
  bot's own chat data/knowledge base — unrelated to CRM tenancy.
- **Background job queue (Celery/RQ/etc.)**: **NOT FOUND.** No Celery/RQ/Dramatiq dependency
  or usage anywhere in `backend/`. The only asynchronous execution is (a) the single
  test-mode-only `threading.Thread` scheduler in `app.py` (§3), and (b) ad-hoc
  `threading.Thread(target=..., daemon=True).start()` calls in `bot_updated.py` for per-message
  handling and inactivity-summary timers — thread-based, not a durable job queue (no retry
  persistence, no queue broker).
- **Caching (Redis/etc.)**: **NOT FOUND.** No `redis`/`flask-caching` dependency; no cache
  layer anywhere in `backend/` (the only "redis" hits in a repo-wide grep are inside
  `backend/venv/` third-party package internals, not application code).
- **Docker/deployment config**: **NOT FOUND.** No `Dockerfile`, `docker-compose.yml`, or any
  `*docker*`-named file anywhere in the repo (checked to depth 2, excluding `node_modules`/
  `venv`).
- **CI/CD config**: **NOT FOUND.** No `.github/` directory, no `.yml`/`.yaml` workflow files
  anywhere in the repo (checked to depth 4, excluding `node_modules`/`venv`). The 10 files in
  `backend/tests/` exist and are runnable via `unittest`/`pytest`, but nothing in the repo
  automates running them.
- **Monitoring/error-tracking (Sentry, etc.)**: **NOT FOUND.** No `sentry-sdk` or comparable
  dependency; error handling throughout is local `try/except` + `current_app.logger`/Python
  `logging` to stdout, with no external error-aggregation integration.

---

## Test suite corroboration

The 10 files under `backend/tests/` (all read/skimmed) exercise: OTP login flow
(`test_auth_otp.py`), employee hard-deletion referential cleanup
(`test_employee_deletion.py`), Google-Form-shaped inbound lead payloads
(`test_google_form_lead_integration.py`), the `Integration`/`agency_id` credential-selection
logic (`test_integration_services.py` — confirms `agency_id` is a credential-lookup key, not a
tenancy field, matching the finding above), lead auto-assignment notification behavior and
admin-must-pick-active-staff validation (`test_lead_assignment.py`), lead list ordering
(`test_lead_ordering.py`), external lead-source de-duplication by `(source_system,
external_id)` (`test_lead_source_ingestion.py`), a full schema/model parity contract
(`test_schema_contract.py` — asserts every SQLAlchemy model's table/columns exist in
`schema.sql`, and that re-running `schema.sql` never clobbers already-configured integration
secrets), AI-chat conversation grouping/pruning (`test_ai_chat_conversations.py`), and the
bot→CRM lead-push HMAC contract (`test_whatsapp_bot_crm_push.py`) — this last file is direct
corroborating evidence for the `bot_updated.py` ↔ CRM integration described in §4/§8.
