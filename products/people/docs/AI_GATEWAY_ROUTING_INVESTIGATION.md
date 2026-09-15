# AI Gateway Routing Investigation — DigiDARA People

**Status:** Investigation only (no code, endpoint, contract, or frontend changes made).
**Scope:** `/api/chatbot/ask`, `/api/admin-ai/chat`, `/api/ai/chat` → `AIGatewayService` → Query Classifier → Live Data Layer → Workflow Guidance Layer → Unified RAG Layer → Response mapping.
**Evidence:** Static trace with file:line references + offline execution of the real production modules (`classify_query`, `LIVE_DATA_INTENTS` matchers, `WORKFLOW_GUIDANCE` regexes, `UnifiedAIService.detect_intent_semantic`, `BaseProvider._compute_relevance_score`, `_rank_results`, `_generate_answer`) against every query in the audit list. All paths below are relative to `products/people/backend/` unless noted.

---

## 1. Executive Summary — Root Causes

| ID | Symptom | Root cause (one line) | Primary code |
|----|---------|----------------------|--------------|
| RC-1 | "show leave today" → operational fallback | Classifier marks the query operational (domain `leave`, action word `show`) but **no live-data intent matcher handles the phrasing**; the gateway treats an operational miss as terminal and never retries other routes | `query_classifier.py:117-123`, `chatbot_live_data.py:255-285`, `ai_gateway_service.py:57-76` |
| RC-2 | "payroll for this month" → policy text | Rule-2 requires an **action word**; "payroll for this month" has none → classified knowledge → in the RAG path `PayrollProvider` **only retrieves policy rows**, so policy text is the only possible answer; the operational payroll handler exists but is unreachable for these phrasings | `query_classifier.py:117-123`, `payroll_provider.py:31-37`, `chatbot_live_data.py:281` |
| RC-3 | "how to edit employee details" → knowledge fallback (admin) | The chat widget sends **admins** to `/api/admin-ai/chat`, which passes `_NO_WORKFLOW`; the workflow-guidance layer is **never consulted** on the admin and `/api/ai/chat` endpoints. Additionally `WORKFLOW_GUIDANCE` lacks patterns for "change/modify …" and "create policy" | `client/src/components/ChatbotWidget.tsx:266-273`, `admin_ai.py:29,99`, `ai.py:28,67`, `chatbot_live_data.py:307-321` |
| RC-4 | "show announcements" → only one announcement | `AnnouncementsProvider` applies a per-chunk relevance filter `score > 0.1`; the query tokenizes to a single token `announcement`, so **every announcement whose title+message lacks the literal word "announcement" is dropped** before ranking. Not `LIMIT 1`, not the ranker, not the formatter, not the gateway | `announcements_provider.py:30-47` (verified empirically: kept=1.00, dropped=0.00) |
| RC-5 | "show policies" incomplete | Same provider-level relevance filter plus answer cap: only policies whose text contains "policy" survive, capped at 10 chunks, **answer assembled from top 5 only** | `policies_provider.py:49-69`, `unified_ai_service.py:291-305` |
| RC-6 | Fallbacks mask valid routes | The gateway has **no cross-route retry**: an operational miss returns `operational_no_data` immediately (never falls through to knowledge/workflow), and adapters replace it with canned text; the chatbot endpoint additionally falls to the Groq local assistant, masking the gap | `ai_gateway_service.py:42-44,73-76`, `admin_ai.py:35-59`, `chatbot.py:77-94` |
| RC-7 | (latent) dead/pivoted live intent | `company_policy` is the **first** live-data intent, but the classifier vetoes all policy nouns to knowledge, so it is unreachable via the gateway; it can only pre-empt other operational intents on phrasings that also mention "policy" | `chatbot_live_data.py:248-256` |

---

## 2. Actual Execution Path (audited)

```
Frontend ChatbotWidget.tsx (259-281)
  ├─ public user  → POST /api/chatbot/public   (bypasses gateway entirely)
  ├─ ADMIN user   → POST /api/admin-ai/chat    (line 268)  ← admins land HERE
  └─ other roles  → POST /api/chatbot/ask      (line 275)
        │
Adapters (thin, P2.4 — no routing logic):
  routes/chatbot.py:36-44   → gateway(workflow_fn=route_workflow_guidance)  ✔ workflow wired
  routes/admin_ai.py:96-101 → gateway(workflow_fn=_NO_WORKFLOW)            ✖ workflow disabled
  routes/ai.py:64-69        → gateway(workflow_fn=_NO_WORKFLOW)            ✖ workflow disabled
        │
AIGatewayService.handle_query (services/ai_gateway_service.py:29-54)
  1. classify_query(message)                     → (is_operational, domain)
  2. if operational  → _live()  → route_live_data (chatbot_live_data.py:288-304)
       ├─ matched + authorized → {route: live_data, response_mode: deterministic_live_data}
       └─ no match/exception   → {route: live_data, response_mode: operational_no_data}  ← TERMINAL
  3. else guidance = workflow_fn(message)        → route_workflow_guidance regex list
       └─ match → {route: workflow_guidance}
  4. else → _knowledge() → UnifiedAIService.handle_query (P2.2 fan-out RAG)
       ├─ success ∧ confidence>0 ∧ sources → {route: knowledge}
       └─ otherwise → {route: fallback, response_mode: knowledge_miss}
        │
Adapter response mapping (response shapes unchanged):
  admin_ai.py:42-80  → live_data answered / _OPERATIONAL_NO_DATA_ANSWER / workflow / knowledge(+legacy AdminAIChatService on miss, line 106)
  ai.py:70-102       → live_data answered / inline no-data text / raw knowledge passthrough
  chatbot.py:59-94   → deterministic_live_data / workflow / knowledge; anything else → _local_fallback → AIWebsiteAssistant (Groq) (line 47-56)
```

**Key structural fact:** the operational route is terminal. `AIGatewayService._live()` (lines 57-76) returns `operational_no_data` on any miss; the gateway never falls through operational misses to workflow guidance or knowledge. Every "wrong fallback" symptom for operational-classified queries originates here.

---

## 3. TASK 1 — Leave Query Failure

### Queries investigated
`show leave today` · `who is on leave today` · `leave status today` · `employees on leave`

### Empirically verified classification (executed against production modules)

| Query | Classifier | Gateway route | Live-data handler selected | Outcome |
|-------|-----------|---------------|---------------------------|---------|
| `show leave today` | `(True, 'leave')` | `_live()` | **NONE** — no matcher fires | `operational_no_data` → canned fallback |
| `who is on leave today` | `(True, 'leave')` | `_live()` | `leave_taken` (perms `leave.approve` ∨ `reports.read`) | deterministic live answer (works when approved leave exists today) |
| `leave status today` | `(True, 'leave')` | `_live()` | **NONE** | `operational_no_data` → canned fallback |
| `employees on leave` | `(False, None)` | workflow(None) → `_knowledge()` | n/a — RAG | returns leave **types/policy text**, not people on leave |
| `leave today` | `(False, None)` | workflow(None) → `_knowledge()` | n/a — RAG | returns leave **types/policy text** |
| `leave status` | `(True, 'leave')` | `_live()` | **NONE** | `operational_no_data` fallback |

### Exact fallback trigger for `show leave today`
1. `_classify_query` (`query_classifier.py:95-127`): not strong-op; no knowledge noun; domain pattern `leave` (`\bleaves?\b`, line 36) matches; `_ACTION_WORDS` finds `show` → **`(True, "leave")`**.
2. `AIGatewayService.handle_query` → `_live(...)` → `chatbot_live_data.route_live_data` (line 288).
3. The how-guard (line 289) does not fire. The 29 `LIVE_DATA_INTENTS` are evaluated in order; the leave matchers are:
   - `leave_balance` — requires literal `"leave balance"` (line 272) ✗
   - `leave_pending` — requires literal `"pending leave"` (273) ✗
   - `leave_requests` — `\bleave requests?\b` (274) ✗ ("leave today" ≠ "leave request")
   - `pending_approvals` (275) ✗
   - `leave_summary` — literal `"leave summary"` (276) ✗
   - `leave_taken` — needs `who|which employees|employees` **before** `take|on + leave` (277) ✗
   - `leave_approved` — needs `"on leave"` or `"approved leave"` (278) ✗
4. `route_live_data` returns `None` (line 304) → gateway returns `{"route": "live_data", "response_mode": "operational_no_data", "intent": "leave"}` (`ai_gateway_service.py:73-76`).
5. Adapter divergence:
   - `/api/admin-ai/chat` → `_OPERATIONAL_NO_DATA_ANSWER` ("I couldn't find matching operational data for that request. Try asking about attendance, leave requests, payroll, tasks, employee profiles, or pending approvals.") — `admin_ai.py:35-39, 49-59`. **This is the exact text the user observed.**
   - `/api/ai/chat` → same text inline, `response_mode=operational_no_data` (`ai.py:78-85`).
   - `/api/chatbot/ask` → `_map_gateway_result` returns `None` (only `deterministic_live_data`/`workflow_guidance`/`knowledge` are mapped, `chatbot.py:62-76`) → `_local_fallback` → `AIWebsiteAssistant` (Groq), whose offline path returns keyword guidance ("Open the Leave or Approvals section…", `ai_hr_service.py:176-179`).

### Root cause (Task 1)
**RC-1.** The classifier's domain+action rule is much broader than the live-data intent registry. Any leave query without a registry phrase ("leave today", "leave status", …) is classified operational but matches no handler. Because the gateway makes the operational route terminal (no fall-through to knowledge/workflow and no second-chance handler), the user gets a canned "no operational data" message **even though a capable handler (`leave("approved")`, lines 183-193) exists** — it is simply never matched because no matcher covers the phrasing.

---

## 4. TASK 2 — Payroll Routing Failure

### Queries investigated
`payroll for this month` · `salary this month` · `current payroll` · `show payroll`

### Empirically verified classification

| Query | Classifier | Route | Outcome |
|-------|-----------|-------|---------|
| `payroll for this month` | `(False, None)` | knowledge (RAG) | **policy text returned** |
| `payroll this month` | `(False, None)` | knowledge (RAG) | policy text |
| `salary this month` | `(False, None)` | knowledge (RAG) | policy text |
| `salary information` | `(False, None)` | knowledge (RAG) | policy text |
| `current payroll` | `(False, None)` | knowledge (RAG) | policy text |
| `payroll report` | `(True, 'payroll')` | `_live()` | **no live matcher** → `operational_no_data` fallback |
| `show payroll` | `(True, 'payroll')` | `_live()` | `payroll` intent (line 281) → payroll summary ✔ |
| `payroll summary` | `(True, 'payroll')` | `_live()` | `payroll` intent → payroll summary ✔ |
| `show pending payroll` | `(True, 'payroll')` | `_live()` | `payroll` intent → pending listing ✔ |

### Why these are classified as knowledge
`_classify_query` rule 2 (`query_classifier.py:110-123`): an operational domain noun counts as operational **only when an action word is also present**. `_ACTION_WORDS` (lines 56-59) is `show|list|who|whose|anyone|anybody|summary|how many|how much|count|pending|my|me|balance|details|status|history|reports|track|mark|assign|update|edit|change|view|check|give|tell`. None of `payroll for this month`, `salary this month`, `current payroll`, `salary information`, `payroll this month` contains one → falls through rule 2, matches no knowledge domain either → `(False, None)` → knowledge route.

### Why policy listing wins in the knowledge path
1. `UnifiedAIService.handle_query` (lines 324-367) computes `SEARCH_PAYROLL` (conf 0.90, keyword pattern `\b(salary|payroll|payslip|net pay|gross pay|deduction|ctc)\b`, line 169) — but **intent only labels the query; retrieval fans out to ALL 12 providers** (`_get_relevant_providers`, lines 192-200, P2.2).
2. `PayrollProvider.retrieve` (`payroll_provider.py:22-72`) does **not read any operational payroll data**. Its only SQL is against `company_policies` with `title/content LIKE %payroll%|salary%|payment%` (lines 31-37). It is a policy-search provider wearing a payroll badge.
3. `PoliciesProvider` additionally contributes every published policy mentioning "payroll".
4. Ranker: the policy chunk scores 1.00 (token "payroll" matched — verified in the evidence run, Section 3); unrelated chunks score 0.00 → the payroll **policy** ranks first and becomes the answer.
5. Admin adapter maps `sources[0].type='policy'` → `source_type="Policy"` (`admin_ai.py:68-79`) → the widget renders payroll policy text for "payroll for this month".

### Does a payroll intent exist? Do operational payroll handlers exist?
**Yes — three intents and one complete handler exist and work, but are unreachable for the failing phrasings:**
- `payroll_paid_employees` (line 279) — "who was paid …" phrasings.
- `payroll_record_employees` (line 280) — "whose payroll … / payroll generated …".
- `payroll` (line 281) — requires `"payroll"` **and** an action verb (`show|summary|how many|total|pending|which|what`) — the same action-word gate as the classifier, so `payroll for this month` would miss it even if it were classified operational.
- Handler `payroll()` (lines 196-219) supports `summary | paid | records | pending` with month parsing (`parse_period`, default = current month) — fully capable of answering "payroll for this month".

### Root cause (Task 2)
**RC-2.** Two stacked action-word gates (classifier rule 2 + the `payroll` intent matcher) reject the natural phrasing "payroll for this month"; the query then degrades to a knowledge path where the only payroll-capable source (`PayrollProvider`) is hard-wired to `company_policies`, so policy text is returned with `source_type="Policy"`. `payroll report` additionally demonstrates RC-1 (operational classification with no matching live handler).

---

## 5. TASK 3 — Workflow Guidance Failure

### Queries investigated
`how to edit employee details` · `how can I update an employee` · `how do I change employee information` · `how to modify employee profile`

### Empirically verified classification

| Query | Classifier | Workflow regex match (chatbot endpoint) | Actual route (admin endpoint) | Outcome |
|-------|-----------|------------------------------------------|------------------------------|---------|
| `how to edit employee details` | `(False, 'workflow_guidance')` | ✔ line 313 `\bhow\b.*\b(edit|update)\b.*\bemployee\b` | **knowledge fallback** | works only on `/api/chatbot/ask` |
| `how can I update an employee` | `(False, 'workflow_guidance')` | ✔ line 313 | **knowledge fallback** | works only on `/api/chatbot/ask` |
| `how do I change employee information` | `(False, 'workflow_guidance')` | ✗ no `change` pattern | knowledge fallback | fails everywhere |
| `how to modify employee profile` | `(False, 'workflow_guidance')` | ✗ no `modify` pattern | knowledge fallback | fails everywhere |
| `how to approve leave` | `(False, 'workflow_guidance')` | ✔ line 309 | knowledge fallback (admin) | works only on `/api/chatbot/ask` |
| `how to create policy` | `(False, 'workflow_guidance')` | ✗ no pattern | knowledge (`SEARCH_POLICY` 0.90) | fails everywhere |

### Execution trace for `how to edit employee details` (observed failure = admin widget)
1. Widget role check (`ChatbotWidget.tsx:266-273`): role `admin|administrator` → **`POST /api/admin-ai/chat`**.
2. Classifier how-to veto (`query_classifier.py:98-103`): `\bhow\s+(?:do|to|can|should)\b` matches → `(False, "workflow_guidance")`.
3. Gateway (`ai_gateway_service.py:46-51`): `guidance = workflow_fn(message)`; for the admin adapter `workflow_fn = _NO_WORKFLOW = lambda message: None` (`admin_ai.py:29`, passed at line 99) → `guidance = None` → **falls to `_knowledge()`**.
4. `UnifiedAIService.detect_intent_semantic("how to edit employee details")` → `SEARCH_EMPLOYEE` 0.90 (keyword `\b(employee|staff|…)\b`, line 170). All 12 providers fan out; `EmployeeProfilesProvider` requires per-chunk `score > 0.2` (`employee_profiles_provider.py:55`) and profile text contains none of the query tokens → 0 chunks; policies/documents also score ≤ threshold → no grounded answer.
5. `UnifiedAIService` returns its canned fallback ("I couldn't find specific information…", `unified_ai_service.py:351-359`) with `confidence=0.0, sources=[]` → gateway returns `route=fallback, response_mode=knowledge_miss` (`ai_gateway_service.py:102-107`).
6. Admin adapter `_map_gateway_result` returns `None` for `route=fallback` (`admin_ai.py:80`) → **legacy `AdminAIChatService.handle_query`** (line 106) → its own policy→announcement→document search → "I couldn't find specific information about that topic in the available policies, announcements, or documents…" (`admin_ai_chat_service.py:560-565`). This is the observed knowledge fallback.

On `/api/chatbot/ask` the same query **works**: `route_workflow_guidance` matches line 313 and returns the Employees→Edit guidance.

### Root cause (Task 3)
**RC-3 (two independent defects):**
- **RC-3a — endpoint asymmetry:** workflow guidance exists only on `/api/chatbot/ask`. `admin_ai.py` and `ai.py` hard-code `_NO_WORKFLOW` ("historically had no workflow-guidance step"), and the widget routes **admins** to `/api/admin-ai/chat`. Result: the persona that most often asks "how do I …" (admins) never reaches the workflow layer. The classifier dutifully emits `domain="workflow_guidance"`, but the gateway silently discards it when `workflow_fn` returns `None` — no signal, no log, no generic how-to response.
- **RC-3b — coverage gaps in `WORKFLOW_GUIDANCE`** (`chatbot_live_data.py:307-321`): no patterns for `change|modify` employee info/profile, nor for "create policy". Those phrasings fall through to knowledge even on `/api/chatbot/ask`.

---

## 6. TASK 4 — Announcement Retrieval Analysis

**Observed:** `show announcements` returns only `E2E Local Announcement` although multiple announcements exist.

### Full retrieval chain for `show announcements` (admin widget)
1. Classifier: `_KNOWLEDGE_NOUNS` matches `announcements` (`query_classifier.py:64-66`) → knowledge path, domain `announcement` (lines 112-116). Deterministic — verified.
2. Workflow: none (admin endpoint) → `_knowledge()`.
3. `UnifiedAIService.detect_intent_semantic` → **`LIST_ANNOUNCEMENTS`, confidence 1.00** ("show announcements" is a verbatim reference phrase, lines 89-94; keyword boost 0.9, line 166). **Intent is informational only — it does not select a provider and does not trigger a listing query.**
4. Fan-out to all 12 providers. The relevant one, `AnnouncementsProvider.retrieve` (`announcements_provider.py:22-72`):
   - SQL: `SELECT … FROM announcements WHERE tenant_id=%s AND status='Published' ORDER BY COALESCE(published_at, created_at) DESC LIMIT 50` (lines 30-36). **No `LIMIT 1`; ordering is recency; filters are tenant + status only.**
   - Per-chunk gate (lines 46-47): `score = _compute_relevance_score(query_tokens, full_text)`; `if score > 0.1 or not query_tokens`.
   - `_tokenize("show announcements") == ["announcements"]` (`show` is a stop word) → single token; `stem_token("announcements") == "announcement"`.
   - **Therefore a chunk survives only if title+message contains the word "announcement" (or a ≥5-char substring inflection).**
5. Ranking: `_rank_results` (`unified_ai_service.py:260-289`) re-scores; each surviving announcement gets keyword_overlap 1.0 (+ recency bonus ≤0.10), dedupe by first-100-normalized-chars, **top 15 kept**.
6. Formatting: `_generate_answer` (lines 291-305) — confidence `0.6*max + 0.4*avg`; **answer = top 5 chunk texts joined with `\n\n---\n\n`**. Verified: 8 chunks in → 5 sections out.
7. Gateway knowledge gate (`ai_gateway_service.py:93`): success ∧ confidence>0 ∧ sources → `route=knowledge`. Sources are passed through **untrimmed** (line 99); `_build_source_list` (lines 307-322) dedupes by provider name (metadata only — does not affect answer text).
8. Admin adapter returns the answer verbatim (`admin_ai.py:68-79`); widget renders `data.answer` (`ChatbotWidget.tsx:288-292`).

### Verified root cause (Task 4)
Empirical run of the provider filter (`BaseProvider._compute_relevance_score`, tokens `["announcements"]`):

| Announcement (title+message) | Score | Verdict |
|------------------------------|-------|---------|
| "E2E Local Announcement" | **1.00** | KEPT |
| "Diwali Celebration 2026" | 0.00 | **DROPPED** |
| "New Wellness Program" | 0.00 | **DROPPED** |
| "Quarterly All-Hands Meeting" | 0.00 | **DROPPED** |

**Cause = the per-chunk relevance filter (`score > 0.1`) inside `AnnouncementsProvider` — not `LIMIT 1` (none exists; DB LIMIT is 50), not the ranker (top 15), not the formatter (top 5), and not gateway trimming.** "E2E Local Announcement" survives *only because its title contains the literal word "Announcement"*. That record is E2E test data created through the announcements API/UI — no seeding code for it exists in this repo. Realistic announcements are filtered out before ranking ever runs.

**Secondary suppression layer:** `status='Published'` (line 33). The announcements API creates records as `Draft` (`routes/notifications.py:315`); publishing is an explicit action (line 348). Never-published announcements are invisible to the AI path by design — verify data state before assuming a code bug.

**Legacy-path note:** on a gateway knowledge miss, `AdminAIChatService.retrieve_announcements` (`admin_ai_chat_service.py:390-437`) returns exactly **one** announcement (`matches[0]`, or `announcements[0]` labelled "Latest announcement: …", lines 415-427). Its `list_all_announcements` (lines 307-338) lists up to 10 titles. That path did not serve the observed response but would exhibit single-item behavior if reached.

---

## 7. TASK 5 — Policy Retrieval Validation (`show policies`)

| Attribute | Value (code-verified) |
|-----------|----------------------|
| Classification | `(False, 'policy')` — knowledge noun veto (`query_classifier.py:64-66,112-116`) |
| Semantic intent | `LIST_POLICIES` 0.90 — **informational only** |
| Retrieval query | `SELECT id,title,content,attachment_name,updated_at FROM company_policies WHERE tenant_id=%s AND is_published=TRUE ORDER BY updated_at DESC, id DESC LIMIT 50` (`policies_provider.py:33-39`) |
| Per-chunk filter | `score > 0.1` against tokens `["policies"]` → a policy survives only if its title/content contains "policy" (`policies_provider.py:49-50`) |
| Provider cap | `chunks[:10]` (line 69) |
| Ranker | top 15; ties ordered by recency bonus, stable within DB order (`unified_ai_service.py:260-289`) |
| Answer formatting | **top 5 chunks only**, joined `\n\n---\n\n` with full policy text each (lines 291-305) |
| Confidence | `0.6*max + 0.4*avg` → 1.0 when all chunks score 1.0 |

**Verdict:** "show policies" is *directionally* correct (policy content, correct route, no fallback) but **not a complete listing**: at most 10 chunk candidates and only **5 full policy texts** in the answer, and any published policy that doesn't contain the word "policy" in its text is silently excluded. A true "all policies" listing exists only in the legacy service (`AdminAIChatService.list_all_policies`, `admin_ai_chat_service.py:274-304`, up to 50 titles, reached only on knowledge-miss). Validation recommendation: seed ≥12 published policies — 10 whose titles contain "Policy" and 2 that don't — and assert the answer shows all 10 "Policy"-titled ones (it currently shows 5).

---

## 8. TASK 6 — Classifier Coverage Audit (empirically executed against production modules)

Legend — Route: **LD**=live data (deterministic), **WF**=workflow guidance, **KN**=knowledge RAG, **FB**=canned fallback. "Correct?" reflects the user's expectation.

| Query | Classification | Route | Live handler / unified intent | Expected | Correct? |
|-------|---------------|-------|-------------------------------|----------|----------|
| `attendance today` | (False, None) | KN | SEARCH_ATTENDANCE 0.90 → policy text | LD attendance | ✗ |
| `attendance summary` | (True, attendance) | LD | `attendance_summary` (reports.read) | LD | ✓ |
| `absent today` | (True, attendance) | LD | `attendance_absent` (reports.read) | LD | ✓ |
| `late today` | (True, attendance) | LD | `attendance_late` (reports.read) | LD | ✓ |
| `show today's attendance summary` | (True, attendance) | LD | `attendance_detailed` (reports.read) | LD | ✓ |
| `who is absent today?` | (True, attendance) | LD | `attendance_absent` (reports.read) | LD | ✓ |
| `leave today` | (False, None) | KN | SEARCH_LEAVE 0.90 → leave types/policy | LD leave | ✗ |
| `leave status` | (True, leave) | **FB** | no matcher → operational_no_data | LD leave | ✗ |
| `leave status today` | (True, leave) | **FB** | no matcher → operational_no_data | LD leave | ✗ |
| `leave requests` | (False, None) | KN | SEARCH_LEAVE 0.96 | LD leave | ✗ (works only with "show") |
| `show leave requests` | (True, leave) | LD | `leave_requests` (leave.approve) | LD | ✓ |
| `show leave today` | (True, leave) | **FB** | no matcher → operational_no_data | LD leave | ✗ |
| `who is on leave today` | (True, leave) | LD | `leave_taken` (leave.approve ∨ reports.read) | LD | ✓ |
| `employees on leave` | (False, None) | KN | SEARCH_LEAVE 0.90 → policy text | LD leave | ✗ |
| `pending leave` | (True, leave) | LD | `leave_pending` (leave.approve) | LD | ✓ |
| `payroll this month` | (False, None) | KN | SEARCH_PAYROLL 0.90 → payroll policy | LD payroll | ✗ |
| `payroll for this month` | (False, None) | KN | SEARCH_PAYROLL 0.90 → **policy wins** | LD payroll | ✗ |
| `salary this month` | (False, None) | KN | SEARCH_PAYROLL 0.90 → payroll policy | LD payroll | ✗ |
| `salary information` | (False, None) | KN | SEARCH_PAYROLL 0.90 → payroll policy | LD payroll | ✗ |
| `payroll report` | (True, payroll) | **FB** | no matcher → operational_no_data | LD payroll | ✗ |
| `current payroll` | (False, None) | KN | SEARCH_PAYROLL 0.90 → payroll policy | LD payroll | ✗ |
| `show payroll` | (True, payroll) | LD | `payroll` (payroll.read ∨ reports.read) | LD | ✓ |
| `payroll summary` | (True, payroll) | LD | `payroll` | LD | ✓ |
| `employee details` | (True, employee) | **FB** | no matcher → operational_no_data | LD employee | ✗ |
| `employee profile` | (False, None) | KN | SEARCH_EMPLOYEE 0.90 → likely fallback | LD employee | ✗ |
| `how to edit employee` / `…details` | (False, workflow_guidance) | WF (chatbot) / **KN** (admin) | WORKFLOW_GUIDANCE ✔ / SEARCH_EMPLOYEE 0.90 | WF | ✓ chatbot, ✗ admin |
| `how can I update an employee` | (False, workflow_guidance) | WF (chatbot) / **KN** (admin) | same | WF | ✓ chatbot, ✗ admin |
| `how do I change employee information` | (False, workflow_guidance) | **KN** | SEARCH_EMPLOYEE 0.90 → fallback | WF | ✗ everywhere |
| `how to modify employee profile` | (False, workflow_guidance) | **KN** | SEARCH_EMPLOYEE 0.90 → fallback | WF | ✗ everywhere |
| `how to approve leave` | (False, workflow_guidance) | WF (chatbot) / KN (admin) | WORKFLOW_GUIDANCE ✔ | WF | ✓ chatbot, ✗ admin |
| `how to create policy` | (False, workflow_guidance) | **KN** | SEARCH_POLICY 0.90 | WF | ✗ everywhere |
| `show policies` | (False, policy) | KN | LIST_POLICIES 0.90 → ≤5 policy texts | KN | ✓ (incomplete, RC-5) |
| `show announcements` | (False, announcement) | KN | LIST_ANNOUNCEMENTS 1.00 → 1 surviving chunk | KN (all) | ✗ (RC-4) |
| `probation period` | (False, None) | KN | SEARCH_PERFORMANCE 0.62 (mislabel) → policy text | KN | ✓ by accident |
| `leave policy` | (False, policy) | KN | SEARCH_LEAVE 1.00 → leave policy text | KN | ✓ |
| `what is the probation period` | (False, None) | KN | SEARCH_POLICY 0.65 → policy text | KN | ✓ |

**Patterns behind every ✗:** (a) classifier action-word gate → KN misroute; (b) live-intent registry gaps → FB; (c) `_NO_WORKFLOW` on admin/ai endpoints → WF never runs for admins; (d) provider relevance filter + caps → KN incompleteness.

---

## 9. TASK 7 — Routing Decision Matrix (actual implemented order)

### Layer 1 — `AIGatewayService.handle_query` (`ai_gateway_service.py:39-54`)
```
classify_query → operational? → live-data → (terminal, even on miss)
              ↘ not operational → workflow_fn(message) → (silent None → skip)
                              ↘ knowledge (UnifiedAIService) → (miss → route=fallback)
```

### Layer 2 — `OPERATIONAL_DOMAIN_PATTERNS` classification order (`query_classifier.py:30-46`)
First matching domain wins — the documented order IS enforced:
**attendance → leave → payroll → tasks → employee → approvals**, then knowledge domains **policy → announcement → document → knowledge base** (`query_classifier.py:68-77`).
Evaluation order of pre-emptions: how-to veto (line 102) → `_STRONG_OPERATIONAL` (104-109) → `_KNOWLEDGE_NOUNS` veto (112-116) → domain+action rule (117-123) → knowledge domains (124-126).

Notable consequences: "employees on leave" resolves to **leave** (leave precedes employee); "payroll report" resolves to payroll; any query containing "policy/announcement/document" is knowledge regardless of operational nouns.

### Layer 3 — `LIVE_DATA_INTENTS` evaluation order (`chatbot_live_data.py:255-285`)
29 intents, first matcher wins:
`company_policy → workforce_summary → attendance_after_time → attendance_detailed → attendance_summary → attendance_late → attendance_wfh → attendance_present → attendance_absent → employee_departments → employee_department → employee_search → employee_joined → employee_inactive → employee_active → employee_count → leave_balance → leave_pending → leave_requests → pending_approvals → leave_summary → leave_taken → leave_approved → payroll_paid_employees → payroll_record_employees → payroll → resignation_notice → resignation_month → resignation_pending`

Deviation from the documented macro-order: `company_policy` is first (dead code via the gateway — the classifier vetoes policy nouns to knowledge); employee intents precede leave intents (opposite of the classifier). A guard (line 289) short-circuits `how …` / `steps|process …` phrasings to `None` before any intent runs.

### Layer 4 — Workflow guidance (`WORKFLOW_GUIDANCE`, lines 307-321)
13 regex pairs, first match wins: payroll-generate → approve-leave → add-employee → mark-attendance → resignation → edit/update-employee → deactivate-employee → view-documents → view-attendance → view-payroll → view-reports → integrations → credentials. Only consulted when `workflow_fn` is wired (chatbot endpoint only).

### Layer 5 — Knowledge providers (`ALL_PROVIDERS`, `providers/__init__.py:114-127`)
Fan-out to **all 12 simultaneously** (no order preference): Policies, Announcements, Documents, Leave, Attendance, Payroll, Recruitment, Performance, Training, Benefits, Tasks, EmployeeProfiles. The central ranker orders by `(keyword_overlap, phrase+recency bonus)`; the answer = top 5 chunk texts.

---

## 10. TASK 8 — Fallback Inventory

| # | Fallback text / behavior | Source file · function | Trigger condition | Masks a valid route? |
|---|--------------------------|------------------------|-------------------|----------------------|
| 1 | "No operational data is available for that request right now." | `ai_gateway_service.py:15` · `_live()` (73-76) | Classifier said operational but `route_live_data` returned None/raised | **Yes** — masks existing handlers (e.g. `leave("approved")` for "show leave today"); never retries knowledge |
| 2 | "I couldn't find matching operational data for that request. Try asking about attendance, leave requests, payroll, tasks, employee profiles, or pending approvals." | `admin_ai.py:35-39` · `_map_gateway_result` (49-59) | gateway `response_mode == "operational_no_data"` | Yes — same trigger as #1; the canned text advertises domains that then fail again |
| 3 | Same text, inline | `ai.py:81-85` · `chat()` | `response_mode == "operational_no_data"` on `/api/ai/chat` | Yes — same as #2 |
| 4 | `route=fallback, response_mode=knowledge_miss` envelope | `ai_gateway_service.py:83-92, 102-107` · `_knowledge()` | UnifiedAIService raised / non-dict / `confidence==0` / empty sources | Neutral marker; masking happens downstream |
| 5 | "I couldn't find specific information about that topic. Please try rephrasing…" | `unified_ai_service.py:351-359` · `handle_query` | zero chunks after provider filtering/ranking | Yes — masks provider-filter over-aggression (RC-4/RC-5) |
| 6 | "I couldn't find specific information about that topic in the available policies, announcements, or documents. Please contact your HR administrator…" | `admin_ai_chat_service.py:559-565` · `handle_query` | gateway knowledge miss → legacy search also empty | Yes — reached by workflow-classified queries on the admin endpoint (RC-3a) |
| 7 | Legacy single-announcement answer ("Latest announcement: X…") | `admin_ai_chat_service.py:414-427` · `retrieve_announcements` | announcement-ish query, zero term matches, ≥1 published row | Yes — returns 1 of N, indistinguishable from a true "latest" question |
| 8 | `_local_fallback` → AIWebsiteAssistant (Groq) | `chatbot.py:47-56, 92-94` | gateway result unmapped (live-data miss, knowledge miss, fallback) | Yes — an LLM answers operational-classified queries with generic guidance, hiding the routing defect; offline path `local_service_fallback` (`ai_hr_service.py:169-214`) |
| 9 | "Live HR database questions are temporarily disabled…" | `ai_hr_service.py:253-259` · `handle` | intent == DATABASE_QUERY in the local assistant | Historical; not on the gateway path |
| 10 | "You don't have permission to view {domain} information." | `chatbot_live_data.py:292` · `route_live_data` | intent matched but permission check fails (`authorized=False`) | No — legitimate authorization response |
| 11 | Workflow no-op | `admin_ai.py:29` / `ai.py:28` · `_NO_WORKFLOW` | every non-operational query on those endpoints | **Yes** — silently disables an entire routing layer for admins |

**Conclusion:** fallbacks #1-#3 and #8 actively mask valid routes; #11 removes a layer wholesale. The gateway's "classify once, route once, terminal on miss" design converts any single-layer gap into a user-visible dead end.

---

## 11. Recommended Fixes (prioritized; no endpoint/contract/frontend changes required)

| Priority | Fix | Target code | Resolves |
|----------|-----|-------------|----------|
| P0 | Wire workflow guidance into the admin and `/api/ai` adapters: pass `route_workflow_guidance` instead of `_NO_WORKFLOW` (the admin contract already has a `workflow_guidance` mapping branch at `admin_ai.py:60-67`) | `admin_ai.py:29,99`; `ai.py:28,67` | RC-3a, Task 3 |
| P0 | Make `AnnouncementsProvider` intent-aware: when the semantic intent is `LIST_ANNOUNCEMENTS` (or no topic terms exist), return all recent published announcements as chunks (the `LIST_*` intents already exist and are currently unused for retrieval) | `announcements_provider.py:46-47`; `unified_ai_service.py:333-347` | RC-4, Task 4 |
| P0 | Add leave live-data matchers: `"leave today"`, `"on leave today"`, `"leave status"` → route to `leave("approved")` / `leave("pending")` (the handler already supports period parsing) | `chatbot_live_data.py:272-278` | RC-1, Task 1 |
| P1 | Loosen the payroll gates: treat `payroll|salary` + temporal phrase (`this month|current|month`) as operational; relax the `payroll` intent matcher to the same trigger set | `query_classifier.py:56-59,117-123`; `chatbot_live_data.py:281` | RC-2, Task 2 |
| P1 | Give the operational route a second chance: on a `route_live_data` miss, try workflow, then knowledge, before returning `operational_no_data` | `ai_gateway_service.py:57-76` | RC-6, Tasks 1-2 |
| P1 | Same intent-aware listing for `LIST_POLICIES` (titles-only list, like legacy `list_all_policies`) and raise the `_generate_answer` top-5 cap for list intents | `policies_provider.py:49-69`; `unified_ai_service.py:291-305` | RC-5, Task 5 |
| P1 | Make the `company_policy` live intent reachable or remove it; re-order `LIVE_DATA_INTENTS` to match the classifier macro-order (employee after leave) or document the divergence | `chatbot_live_data.py:255-285` | RC-7 |
| P2 | Extend `WORKFLOW_GUIDANCE` coverage: `change|modify` employee info/profile, create policy, and other uncovered how-tos | `chatbot_live_data.py:307-321` | RC-3b |
| P2 | Log the discarded workflow intent (`domain == "workflow_guidance"` with `guidance is None`) so this failure mode is observable | `ai_gateway_service.py:46-51` | RC-3a observability |
| P2 | Clean up the `E2E Local Announcement` test record from tenant DBs; either give `PayrollProvider` operational payroll rows or rename it to reflect that it is policy-only | data + `payroll_provider.py` | RC-2 clarity |

**Constraint compliance:** every fix above is internal to services (classifier matchers, provider filters, gateway seams); endpoint URLs, request/response contracts, response shapes, and frontend code remain untouched.

---

## 12. Evidence Appendix

Verification method (offline, no DB required): executed the production modules directly — `services.query_classifier.classify_query`, `services.chatbot_live_data.LIVE_DATA_INTENTS` matchers + `route_workflow_guidance`, `services.ai.unified_ai_service.UnifiedAIService.detect_intent_semantic/_rank_results/_generate_answer`, and `services.ai.providers.BaseProvider._compute_relevance_score`/`stem_token` — against every audit query and the provider-filter simulations reproduced in Sections 6 and 8. The decisions in the Section 8 table are **empirical outputs, not estimates**. Confirmed limits along the retrieval chain: DB `LIMIT 50` per provider → provider filter `score > 0.1` (this is where announcements die) → provider `chunks[:10]` → ranker top 15 → answer top 5.

*End of report.*
