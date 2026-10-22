# DigiDARA AI Powered CRM — AI Capability & AI Workspace Audit

Synthesized from `BACKEND_RAW_NOTES.md` §2/§3 (AI system + AI follow-ups, full read of
`routes/ai_copilot.py`, `routes/ai_followups.py`, `services/ai_service.py`,
`services/ai_followup_schedule_service.py`, `models/ai_interaction.py`, `models/ai_followup.py`)
and `CRM_SCREEN_INVENTORY.md` §7/§8 (`AIChat.jsx`, `AIFollowups.jsx`, full reads).

There are **two separate, architecturally distinct AI systems** in this repository — do not
conflate them:

1. **AI Chat / Copilot** (`/ai-chat`) — the "AI CRM Workspace" candidate. **Read-only.**
2. **AI Follow-ups** (`/ai-followups`) — a narrow, semi-autonomous message-generation-and-send
   engine scoped to one thing: nudging open leads. **Can send real messages, cannot touch any
   other CRM object.**

A third AI system exists but is **outside the CRM application entirely**: `bot_updated.py`'s own
OpenAI GPT-4o / Ollama-based chat classification, run as a standalone WhatsApp bot process with
its own database — relevant to the WhatsApp channel, irrelevant to "can the AI operate the CRM."

---

## AI Provider / Model Inventory

| System | Provider | Model | Config source | Notes |
|---|---|---|---|---|
| AI Chat planner + synthesis | Groq | `GROQ_MODEL` config, default `openai/gpt-oss-120b` (Groq-hosted OSS model, not literal OpenAI API) | `config.py` | Fallback chain `qwen/qwen3.6-27b,openai/gpt-oss-20b` on JSON-decode failure or 404 |
| Lead scoring overlay | Groq | same `GROQ_MODEL` | `config.py` | Deterministic point-based scorer always runs as baseline; LLM only overlays tag/score/reason |
| Communication thread summaries | Groq | hardcoded `llama3-8b-8192` | `services/ai_service.py:123` | Does not use configurable `GROQ_MODEL` — inconsistency, and this specific id may itself be retired upstream |
| AI Follow-up message generation | Groq | `CompanySettings.ai_followup_llm_model` → `GROQ_MODEL` → hardcoded fallback `llama-3.3-70b-versatile` | `ai_service.py::generate_followup_message` | The final hardcoded fallback is itself a retired Groq model id, not remapped in this code path — a fresh default install could silently fail over to the deterministic template |
| Standalone WhatsApp bot (`bot_updated.py`) | OpenAI (primary) + local Ollama (fallback) | `gpt-4o` / `llama3.2:3b` | env vars | Separate deployable, separate DB, not part of the CRM's AI surface |

There is **no vector database, no embeddings, no RAG, no knowledge-base retrieval system** in
the CRM backend (`bot_updated.py` has a crude non-vector "knowledge.txt" flat-file replaced
wholesale on each upload — see `SECURITY_AUDIT.md` for the associated risk — but this belongs to
the standalone bot, not the CRM).

**Tool-calling mechanism:** Native LLM function/tool-calling is **not used**. No Groq call
anywhere passes `tools=[...]`/`tool_choice`. Instead, `ai_copilot.py` implements a **two-stage
planner→deterministic-executor→synthesis pattern in application code**: the LLM's only two jobs
are (1) pick one tool name from a closed enum and rewrite the user's query, and (2) rephrase an
already-computed, permission-scoped answer into prose. All data access is plain
SQLAlchemy, executed regardless of what the LLM "wants." This is a deliberate design choice
(the planner's system prompt explicitly instructs: *"Never invent data, write SQL, modify
records, or answer the question yourself"*) — it appears engineered specifically to make write
actions structurally impossible for the LLM to trigger, not merely unimplemented.

---

## AI WORKSPACE CAPABILITY MATRIX (35 items)

Status vocabulary per audit brief. Evidence file:line refers to `BACKEND_RAW_NOTES.md` /
`CRM_SCREEN_INVENTORY.md` unless a repo path is given directly.

| # | Capability | Status | Evidence |
|---|---|---|---|
| 1 | One AI workspace | **IMPLEMENTED** | Single `/ai-chat` route/page; `AI Follow-ups` is a separate operational console, not a second general workspace |
| 2 | CRM data querying | **IMPLEMENTED** | 12 read-only tools (`leads`, `conversion`, `demand`, `customers`, `tasks`, `followups`, `communications`, `employees`, `campaigns`, `notifications`, `workflows`, `overview`) — `ai_copilot.py` `AGENT_TOOLS`/`dispatch` |
| 3 | Cross-module search | **PARTIALLY IMPLEMENTED** | `overview` tool joins Lead+Customer+Task; each other tool is single-module. No general free-text search-everything tool (that exists as a separate, non-AI feature: `GET /api/search/`) |
| 4 | Record creation | **NOT FOUND** | No write path from AI Chat anywhere in `ai_copilot.py` |
| 5 | Record editing | **NOT FOUND** | Same |
| 6 | Record deletion | **NOT FOUND** | Same |
| 7 | Campaign creation | **NOT FOUND** | Not a tool; and even human-driven campaign creation via UI doesn't touch AI |
| 8 | Campaign modification | **NOT FOUND** | — |
| 9 | Campaign scheduling | **NOT FOUND** | — |
| 10 | Campaign launching | **NOT FOUND** | — |
| 11 | Campaign analysis | **PARTIALLY IMPLEMENTED** | `campaigns` tool can read/summarize campaign rows, but campaign "sent/opened/reply" numbers it would analyze are themselves fabricated at the source (`routes/campaigns.py::send()` — see `MISSING_FEATURES.md`), so any AI analysis of campaign performance is analyzing fake data |
| 12 | Workflow creation | **NOT FOUND** | — |
| 13 | Workflow modification | **NOT FOUND** | — |
| 14 | Analytics queries | **IMPLEMENTED** | `conversion`, `demand`, `overview` tools run real aggregate queries |
| 15 | Report creation | **NOT FOUND** | AI Chat can answer analytics questions ad hoc but cannot create/save a persisted "report" object (Reports module is entirely separate, non-AI, in `routes/reports.py`) |
| 16 | Customer segmentation | **NOT FOUND** | No tool creates or persists a segment; `customers` tool only answers counts/breakdowns |
| 17 | Email execution | **NOT FOUND** | No AI Chat tool sends email |
| 18 | WhatsApp execution | **NOT FOUND** | No AI Chat tool sends WhatsApp (contrast with AI Follow-ups, a *separate* system — see below) |
| 19 | SMS execution | **NOT FOUND** | No SMS capability exists anywhere in the application (see `INTEGRATION_INVENTORY.md`) |
| 20 | Voice execution | **NOT FOUND** | No voice/calling capability exists anywhere in the application |
| 21 | Settings modification | **NOT FOUND** | — |
| 22 | Navigation | **NOT FOUND** | AI Chat answers render tables/sections but do not deep-link/navigate the app to another screen (contrast: Dashboard's own non-AI insight panels *do* deep-link to filtered `/leads` views) |
| 23 | Multi-step plans | **NOT FOUND** | The planner performs exactly one tool call per user message; no multi-tool chaining, no plan decomposition |
| 24 | Conversation memory | **IMPLEMENTED** | Persisted in `ai_interactions` table, keyed by `conversation_id`; last `AI_CHAT_CONTEXT_MESSAGES` (default 6) prior Q&A pairs fed back into the planner prompt to resolve pronouns ("them", "those") — `ai_copilot.py::conversation_context()` |
| 25 | User permissions | **IMPLEMENTED** | Independently enforced twice: `scoped_query()`/`staff_scope_exceeded()` at query time, and `unavailable = used_sources - authorized` checked again post-dispatch |
| 26 | Approval before dangerous actions | **NOT FOUND** (nothing to approve) | No write action exists in AI Chat to gate; **AI Follow-ups**, which does write (sends messages), has stop/skip *rules* but no per-message human-approval requirement when the scheduler runs autonomously — see "AI Safety" below |
| 27 | Audit trail | **PARTIALLY IMPLEMENTED** | Every AI Chat Q&A is logged to `ai_interactions` (prompt/response/model/sources/status) — a real record, but it's a chat log, not an "AI performed action X on record Y" audit trail, because the AI never performs actions in this system |
| 28 | Interactive tables | **IMPLEMENTED** | `AnswerTable` component renders a real `<table>` from `data.table.{columns,rows}` when the backend returns tabular data (`AIChat.jsx`) |
| 29 | Interactive charts | **NOT FOUND** | Confirmed no chart rendering anywhere in `AIChat.jsx` despite recharts being used elsewhere in the app — answers are text/bullets/tables only |
| 30 | Interactive CRM cards | **NOT FOUND** | No clickable record-card rendering found in `AIChat.jsx` |
| 31 | Forms inside conversation | **NOT FOUND** | Composer is a single textarea; no in-chat form rendering |
| 32 | Cross-module reasoning | **PARTIALLY IMPLEMENTED** | Only the `overview` tool crosses modules (Lead+Customer+Task); everything else is single-tool/single-module per turn, and tools cannot be combined within one answer |
| 33 | Autonomous execution | **NOT FOUND** in AI Chat / **PARTIALLY IMPLEMENTED** in AI Follow-ups (see below) | — |
| 34 | Error recovery | **PARTIALLY IMPLEMENTED** | `llm_json()` retries through a model-fallback chain on JSON-decode failure or 404; on total failure the deterministic path / `fallback_followup()` template substitutes rather than the request failing outright — this is provider-level resilience, not task-level "recover and retry a failed multi-step plan" (no multi-step plans exist to recover) |
| 35 | Confirmation / preview before execution | **NOT FOUND** in AI Chat (nothing to execute) / **PARTIALLY IMPLEMENTED** in AI Follow-ups | Follow-up messages are generated first and previewed/editable in a textarea before a human clicks Send in the UI flow — but the background scheduler (`process_due_followups`) can generate-and-send in the same pass with **no human review step**, gated only by deterministic stop/skip rules, not an approval UI |

### AI Workspace Readiness Score

Counting only full **IMPLEMENTED** = 1 point, **PARTIALLY IMPLEMENTED** = 0.5 point, everything
else = 0:

- Implemented (1.0): #1, 2, 14, 24, 25, 28 → 6 × 1.0 = 6.0
- Partially implemented (0.5): #3, 11, 27, 32, 34, 35 → 6 × 0.5 = 3.0
- Total = 9.0 / 35 = **25.7%**

**AI Workspace Readiness ≈ 26 / 100.**

This score is driven almost entirely by the *querying/answering* half of the capability list
(items 1-3, 14, 24-29 cluster positively); the entire *execution* half (4-10, 12-13, 15-23, 30-31,
33) is empty. The product has built the "ask" half of a conversational CRM workspace and none of
the "do" half.

---

## AI ACTION / TOOL AUDIT

Only tools **actually found in the repository** are listed (per audit brief — none invented).

### AI Chat tools (`ai_copilot.py`, all read-only)

| Tool name | Purpose | Implementation | DB operation | Confirmation required |
|---|---|---|---|---|
| `leads` | Lead counts/breakdowns/detail table | `lead_answer()` | SELECT/aggregate on `Lead` | N/A (read-only) |
| `conversion` | Won/lost rates by category | `conversion_answer()` | SELECT/aggregate on `Lead` | N/A |
| `demand` | Lead volume by business line | `demand_answer()` | SELECT/aggregate on `Lead` | N/A |
| `customers` | Customer counts/breakdown | `customer_answer()` | SELECT on `Customer` + `Lead` join | N/A |
| `tasks` | Task listing/counts | `task_answer()` | SELECT on `Task` | N/A |
| `followups` | Due follow-ups | `followup_answer()` | SELECT on `Lead` + `AIFollowUpHistory` | N/A |
| `communications` | Message log summaries | `communication_answer()` | SELECT on `MessageLog` | N/A |
| `employees` | Staff listing | `simple_module_answer(User,...)` | SELECT on `User` | N/A |
| `campaigns` | Campaign listing/stats | `simple_module_answer(Campaign,...)` | SELECT on `Campaign` | N/A |
| `notifications` | Notification listing | `simple_module_answer(Notification,...)` | SELECT on `Notification` | N/A |
| `workflows` | Workflow rule listing | `simple_module_answer(WorkflowRule,...)` | SELECT on `WorkflowRule` | N/A |
| `overview` | Cross-cutting KPIs | `overview_answer()` | SELECT/aggregate on `Lead`+`Customer`+`Task` | N/A |

**No `create_lead`, `update_lead`, `delete_lead`, `send_email`, `send_whatsapp`,
`create_campaign`, `launch_campaign`, `create_workflow`, `modify_settings`,
`navigate_to_screen`, or any other write/action tool exists anywhere in the codebase.** All are
absent, not merely disabled — there is no dead code, no TODO stub, no commented-out
implementation for any of them.

### AI Follow-ups "tools" (not exposed to the chat LLM — a separate, narrower autonomous system)

| Function | Purpose | Autonomy | Gating before effect |
|---|---|---|---|
| `generate_followup_message()` | Groq-generated nudge text for one lead | Human-triggered (`POST /ai-followups/lead/<id>/generate`) or scheduler-triggered | None — generation always happens if not stopped/skipped |
| `send_history()` / `send()` | Transmits the generated message via real WhatsApp/Email | Human click **or** autonomous, inside `process_due_followups()` when the scheduler runs unattended | `stop_reason()` (opt-out phrase, terminal lead status, automation paused, max-count reached) + `skip_reason()` (recent human message exists, open task exists) — deterministic rule gates, **no LLM-driven or per-message human-approval gate** in the autonomous path |
| `process_due_followups(limit)` | Batch: finds due leads, generates, and sends in one pass | Autonomous when invoked by the local test-mode scheduler thread (`app.py::start_local_followup_scheduler`, **only active if `AI_FOLLOWUP_TEST_MODE=1`**) or by an external cron hitting `POST /ai-followups/run` | Same stop/skip rules; this is the one place in the entire application where an AI-originated action reaches a real customer with no human in the loop by default |

This is the **only genuinely autonomous AI action in the product** — and it is scoped
exclusively to "send a follow-up nudge message to a lead," never to CRUD, campaigns, or
workflows.

---

## Cross-Module Reasoning (Step 18)

| Pair | Can the AI reason across both from one query? |
|---|---|
| Leads + Contacts/Customers | Partial — `overview` tool joins them; `customers` tool joins `Lead` only for category, not full cross-reasoning |
| Contacts + Customers | N/A — this codebase does not distinguish "contacts" from "customers" as separate entities (customers *are* converted leads) |
| Customers + Deals | N/A — there is no separate `Deal`/`Opportunity` entity; `Lead.deal_value` is a plain field on the lead itself |
| Leads + Campaigns | **No** — no tool joins `Lead` and `Campaign` data |
| Campaigns + Revenue | **No** — and campaign "revenue" data would be fabricated anyway (see fabricated open/reply metrics) |
| Customers + Purchases | N/A — no purchase/order entity exists in this CRM |
| Campaigns + Communication | **No** — `communications` tool only reads `MessageLog`, not joined to `Campaign` performance in the AI layer |
| Sales + Marketing | **No** cross-tool reasoning; each is a separate, non-combinable tool |
| CRM + Analytics | **Yes**, partially — `conversion`/`demand`/`overview` are themselves analytics tools reading CRM tables directly |
| CRM + Automation | **No** — `workflows` tool lists rules but does not reason about which leads a rule would affect |

**Verdict: the AI has access to a set of isolated, single-purpose query endpoints dispatched by
a closed-enum planner — not a unified CRM data/tool layer capable of combining information
across modules within one answer.** Only the purpose-built `overview` tool crosses more than one
table, and it does so via hardcoded joins, not general-purpose reasoning.

---

## Conversation Memory (Step 19)

**Real and backend-persisted**, not a demo. Worked example from the audit brief:

> "Show Facebook leads." → "Create a WhatsApp campaign for them." → "Change the time to 11 AM."

- Step 1 works: the `leads` tool with a `source` filter would answer this (assuming "Facebook"
  maps to a valid `source` enum value — the `Lead.source` CHECK constraint allows
  `website/chatbot/whatsapp/email/inperson`; there is **no `facebook` source value in the
  schema**, so this specific example would likely fail at the data layer regardless of AI
  capability — worth noting as a realistic query the current lead-source taxonomy doesn't even
  support).
- Step 2 **cannot work**: there is no `create_campaign` tool, and even if pronoun resolution
  ("them") correctly identified the lead set from step 1's context (which the
  `conversation_context()` mechanism is designed to support), there is no write path to act on
  it.
- Step 3 is moot, since step 2 never executes.

**Conclusion: the memory *mechanism* (context window of last 6 Q&A pairs, fed into the planner
prompt to resolve pronouns) is real and would correctly carry "them" forward for a *read*
follow-up question — but the AI Workspace cannot execute the worked example in the audit brief
because the second turn requires a write action that does not exist.**

---

## AI Safety / Control (Step 20)

| Control | Status | Evidence |
|---|---|---|
| Confirmation before destructive actions | N/A in AI Chat (no destructive actions exist to confirm) | — |
| Approval flow before AI Follow-up autonomous send | **NOT FOUND** in the scheduler path | `process_due_followups()` sends immediately once stop/skip rules pass — no queue-for-human-approval step |
| Permission checks | **IMPLEMENTED**, twice-redundant | `scoped_query()` + post-dispatch `unavailable` check (AI Chat); standard `permission_required` decorators (AI Follow-ups routes) |
| Role-aware AI | **IMPLEMENTED** | Staff users get a narrower `scope` than admins; `staff_boundary_result()` substitutes a fixed refusal message rather than letting the LLM improvise around a denied scope |
| Audit logging | **PARTIALLY IMPLEMENTED** | `ai_interactions` logs every chat turn; `ai_followup_prompt_logs` logs every follow-up generation prompt/response (indefinitely, unpruned — a PII-retention concern, see `SECURITY_AUDIT.md`); neither is a generalized "AI took action X" audit trail because so little AI-initiated action exists |
| Dry runs | **NOT FOUND** | — |
| Rollback | **NOT FOUND** | — |
| Tool restrictions | **IMPLEMENTED by construction** | The closed `AGENT_TOOLS` enum and hardcoded `dispatch` dict make it structurally impossible for the planner LLM to invoke anything beyond the 12 read-only tools, regardless of prompt injection attempts in user input — this is a genuine, well-engineered safety property |
| Dangerous-action protection (delete/campaign-launch/bulk-send/billing/org-settings/permissions) | **N/A for AI Chat** (cannot touch any of these); **partially relevant to AI Follow-ups** (can bulk-send messages autonomously, gated only by deterministic rules, not a kill-switch beyond `CompanySettings.ai_followups_enabled`) | — |

**Overall: the AI system is safe by omission rather than by a general-purpose guardrail/approval
framework** — it can't do anything dangerous mainly because it can't do almost anything at all.
The one place actual autonomy exists (AI Follow-up sends), the safety net is deterministic
business rules (opt-out detection, terminal status, max-count), not an approval workflow, and
there is no human-in-the-loop requirement when the automated scheduler is active.

---

## STEP 45 — Final AI Workspace Question

> **If a customer signs up for my CRM SaaS, creates their organization, logs in, opens ONE AI
> CRM Workspace, and starts talking to it, can they realistically operate the entire CRM from
> that conversation today?**

# NO

They cannot even reach this point through self-service signup/organization-creation (see
`SAAS_READINESS_AUDIT.md`), but taking the question purely on the AI capability itself:

- **Can search CRM data**: Yes, across 12 read-only query tools.
- **Can understand CRM context**: Yes, with real conversation memory for pronoun resolution.
- **Create/edit/delete records**: No — no write tool exists.
- **Create/modify/schedule/launch campaigns**: No.
- **Analyze campaigns**: Only nominally — the underlying campaign performance data it would
  analyze is itself fabricated (fixed 42%/12% open/reply rates), not measured.
- **Create/modify workflows**: No.
- **Create reports / query analytics**: Analytics queries yes (read-only); persisted "report
  creation" no.
- **Segment customers**: No.
- **Send email/WhatsApp/SMS/voice**: No — not from the chat. (A *separate*, narrower system —
  AI Follow-ups — can autonomously send WhatsApp/Email, but only pre-scoped nudge messages to
  leads, never from a conversational instruction, and SMS/voice don't exist anywhere in the
  product.)
- **Modify settings**: No.
- **Navigate CRM screens**: No — answers don't deep-link.
- **Remember conversation context**: Yes.
- **Respect user permissions**: Yes, robustly (double-enforced).
- **Request confirmation**: N/A — nothing to confirm, since it can't act.
- **Execute multi-step actions**: No — one tool call per turn, no planning/chaining.
- **Recover from errors**: Partially — provider-level model fallback exists; no task-level
  retry/recovery because there are no multi-step tasks.

**The product has built a genuinely solid, safely-scoped read-only CRM analyst chatbot — not an
AI CRM Workspace capable of operating the CRM.** The gap between "what exists" and "what the
audit brief's target experience requires" is the entire write/execution half of the capability
matrix (18 of 35 items are flat NOT FOUND, another 6 are only partial).
