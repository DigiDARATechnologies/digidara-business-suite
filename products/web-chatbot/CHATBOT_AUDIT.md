# CHATBOT_AUDIT.md — Digidara Website AI Chatbot

Audit of `products/web-chatbot/` (this file's folder is the "project root" used below).
Everything here comes from reading the code and, for the cancellation bug, from **read-only** queries against the running local database plus one embedding call per probe query. No secrets are reproduced (`***`). "Not found" means I searched and the code does not do it.

---

## 1. PROJECT OVERVIEW

### Tech stack

| Layer | What is used | Where |
|---|---|---|
| Frontend | Next.js 16 (App Router), React 19, Tailwind 3.4, TypeScript | `frontend/package.json` |
| Embeddable widget | Hand-written vanilla JS, no framework | `frontend/public/widget.js` |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Uvicorn (single worker) | `backend/requirements.txt`, `backend/Dockerfile` |
| Database | MySQL (via PyMySQL). Tests use SQLite. | `backend/database.py`, `backend/tests/conftest.py` |
| Vector store | **None.** Embeddings are stored as a JSON column in MySQL; cosine similarity is computed in Python (numpy) | `models.KnowledgeChunk.embedding`, `embeddings.cosine_similarity` |
| LLM | OpenAI Chat Completions. Default model `gpt-4o-mini` (`CHAT_MODEL` env, empty in the local `.env` so the default applies) | `backend/ai_client.py` |
| Embeddings | OpenAI `text-embedding-3-small` (`EMBEDDING_MODEL`) | `backend/embeddings.py` |
| Payments | Razorpay over plain `httpx` (no SDK) | `backend/billing_service.py` |
| Email | Gmail SMTP (stdlib `smtplib`) | `backend/email_client.py` |
| Hosting | Local: Docker Compose (frontend :3000, backend :8001→8000). `PROJECT_SPEC.md` names Vercel + Railway/Render, but nothing in the code deploys anywhere. Docker Compose has **no MySQL service**; the DB is an external server reached through `DATABASE_URL` (`host.docker.internal:3306` locally). Production hosting is not determinable from the code. | `docker-compose.yml` |

### Folder structure

```
products/web-chatbot/
├── backend/
│   ├── main.py                 FastAPI app, CORS + security-header middleware, router registration
│   ├── routers/                HTTP endpoints
│   │   ├── chat.py             POST /api/chat, GET /api/chat/history   <- the core flow
│   │   ├── knowledge.py        upload / list / delete knowledge sources
│   │   ├── leads.py            /api/leads (list, capture, patch, sync-crm)
│   │   ├── widget.py           GET /api/widget/{agent}/config (public branding)
│   │   ├── agents.py, auth.py, google_auth.py, billing.py, overview.py, usage.py
│   │   └── whatsapp.py, messenger.py, instagram.py   (Meta webhooks)
│   ├── ai_client.py            OpenAI chat calls (reply + lead extraction)
│   ├── embeddings.py           embed_texts(), cosine_similarity()
│   ├── text_chunking.py        chunk_text()
│   ├── pdf_extract.py          PDF -> text (pypdf)
│   ├── billing_service.py      token metering + Razorpay
│   ├── handoff.py              "talk to a human" detection + owner email
│   ├── rate_limit.py, widget_domains.py, lead_validation.py, security.py, auth.py
│   ├── models.py, schemas.py   SQLAlchemy models, Pydantic schemas
│   ├── alembic/versions/       27 migrations
│   └── tests/                  pytest (157 tests)
├── frontend/
│   ├── app/                    pages: landing, login, signup, dashboard, legal
│   │   └── dashboard/          page.tsx (shell), AgentWorkspace.tsx (setup wizard), Overview/Billing views
│   ├── components/             ui.tsx, AuthLayout, ThemeToggle, dashboard/charts
│   ├── lib/                    typed API clients (agents, chat, knowledge, leads, billing…)
│   └── public/widget.js        the embeddable chat widget
├── docs/TENANT_ISOLATION.md
├── docker-compose.yml, PROJECT_SPEC.md, README.md
```

### Run locally

Per `README.md`: copy `.env.example` → `.env` and `backend/.env.example` → `backend/.env`, fill values, then from `products/web-chatbot/`:

```sh
docker compose up --build
```

Frontend `http://localhost:3000`, backend health `http://localhost:8001/health`. The backend container runs `alembic upgrade head && uvicorn main:app --host 0.0.0.0 --port 8000` (`backend/Dockerfile`).
Caveats found: `docker-compose.yml` reads `DATABASE_URL_DOCKER_LOCAL` while `.env.example` defines `DATABASE_URL_DOCKER`, and the README says MySQL runs under Compose but no `mysql` service exists. Non-Docker: `cd backend && python main.py` (dev reloader) and `cd frontend && npm run dev`.

---

## 2. END-TO-END CHAT WORKFLOW

### Step by step (website widget → reply)

1. **Widget load** (`frontend/public/widget.js`): reads `data-agent-id`, `data-widget-key`, `data-api-url` from its own `<script>` tag. It then calls `GET /api/widget/{agent_id}/config?key=…` (branding, welcome, lead fields, quick questions) and `GET /api/chat/history?agent_id&widget_key&visitor_id` (redraw old messages). A `403` from `/config` makes the widget remove itself (domain not allowed).
2. **Visitor sends a message** (form `submit` handler). If lead capture is configured and not already done (`localStorage dg_lead_done_<agent>`), the widget first runs its own scripted Q&A (name → email → phone) and posts it to `POST /api/leads/capture`; only then it sends the original message via `performChatRequest(text)`.
3. **Request**: `POST {apiBase}/api/chat` with JSON `{agent_id, widget_key, visitor_id, message}` (`performChatRequest`).
4. **Middleware** (`backend/main.py`): `SmartCORSMiddleware` (any origin for `/api/chat*`, `/api/widget*`, `/api/leads*`) and `SecurityHeadersMiddleware`.
5. **Endpoint** `routers/chat.py::chat()`:
   - `Depends(_check_chat_rate_limit)` → `rate_limit.enforce_chat_limits`: 20 requests/60 s per IP **and** 60/60 s per agent (in-memory).
   - `_resolve_tenant_id(db, auth_user, body.widget_key)`: logged-in dashboard user → their tenant (`is_test=True`); otherwise `Tenant.widget_key == widget_key` (404 if unknown).
   - Agent lookup: `select(Agent).where(Agent.id == body.agent_id, Agent.tenant_id == tenant_id)`.
   - `enforce_widget_origin(request, agent)` (not for dashboard test chats): the browser `Origin` host must be `localhost`, `127.0.0.1`, the platform host, or in `agent.allowed_domains`.
   - `_get_or_create_conversation(...)` keyed by (tenant, agent, `visitor_id`, channel). `channel = "test"` for dashboard chats, else `agent.channel`.
   - Saves the visitor `Message`.
   - Non-test: get/create the `Lead` (stage `New`); if `lead.stage != "Contacted"` call `_update_lead_intelligence` (a **second LLM call**, see §5/§7).
   - **Credit gate**: `has_credit(db, tenant_id)`; if the balance is ≤ 0 the AI is skipped (dashboard: HTTP 402; visitor: fixed reply, see §6).
   - `history = _load_history(db, conversation.id)`: the last `MAX_HISTORY_MESSAGES` (6) messages, oldest first, **including the message just saved**; leading assistant turns are dropped.
   - `retrieval_query = _build_retrieval_query(body.message, history[:-1])` (see §3: this is the bug).
   - `missing_lead_fields = _missing_required_lead_fields(agent, lead)`; `knowledge_chunks = [] if missing_lead_fields else _retrieve_knowledge(db, agent, retrieval_query)`.
   - `system_prompt = _build_system_prompt(agent, knowledge_chunks, missing_lead_fields)`.
   - `reply = generate_reply(system_prompt=system_prompt, history=history)` → `ai_client.generate_reply`.
   - Saves the agent `Message`, then `billing_service.record_usage(...)` (writes `TokenUsage`, decrements `tenants.token_balance`), then one `db.commit()`.
6. **Response**: `ChatResponse(conversation_id, reply)` JSON → widget `appendMessage(data.reply, "bot")` → `renderBotHtml`.

**Streamed or all at once?** All at once. `client.chat.completions.create(...)` has no `stream=` argument (`grep stream=` → not found); the widget uses `fetch(...).then(res.json())`. The only "live" feel is the typing-dots indicator.

### The exact messages array sent to the LLM

`ai_client.py::generate_reply`:

```python
response = client.chat.completions.create(
    model=model,                      # os.environ.get("CHAT_MODEL") or "gpt-4o-mini"
    max_tokens=effective_max_tokens,  # MAX_RESPONSE_TOKENS, 600 locally
    messages=[{"role": "system", "content": system_prompt}, *history],
)
```

So the array is **one system message + up to the last 6 chat messages** (user/assistant alternating, last one is the current user message). There is no separate "context" message: retrieved chunks live **inside the system prompt**.

`chat.py::_build_system_prompt` assembles `"\n\n".join(parts)`, in this order:

1. `f"You are {agent.name}, an AI assistant for a business. Tone: {agent.tone}."`
2. No-delayed-follow-up rule:
   `"You reply once per visitor message and have no ability to check something and message back later ... Never say things like "hold on", "give me a moment", "let me check and get back to you" ..."`
3. Only if `agent.channel in ("website","whatsapp")`:
   `"You cannot transfer, connect, or hand this conversation off to a human team member -- that capability does not exist on this channel. ..."`
4. Only if required lead fields are still missing: a `LEAD CAPTURE — do this before anything else:` block telling the model to ask for the missing fields and **not** answer the question yet.
5. Only if `agent.rules`: `f"Rules: {agent.rules}"` (this is the dashboard's "System prompt" textarea).
6. **If chunks were retrieved**:
   `"KNOWLEDGE BASE (your only source of facts about this business):\n" + "\n\n".join(f"[{c.source_name}]\n{c.text}" ...)` followed by `"Grounding rules — follow strictly: ... Answer ... using ONLY facts found in the KNOWLEDGE BASE above. ... If the KNOWLEDGE BASE truly does not cover something ... say so plainly — e.g. "I don't have that information yet, but I can pass your question along to the team." Never guess ..."`
   **If none were retrieved**:
   `"No knowledge base content was retrieved for this message. Do not answer questions about the business, its products, policies, pricing, or services from general knowledge or assumptions — say you don't have that information yet and offer to pass the question along to the team. You may still greet the visitor and make normal conversation."`
7. `_formatting_instructions(agent.channel)`: channel-specific style rules (website: short paragraphs, `- ` bullets, `**bold**`; WhatsApp: `*bold*`; Instagram/Messenger: no markdown).

Shape of the final array for the failing question (from the real conversation in the local DB):

```jsonc
[
  {"role": "system",    "content": "You are Sales Assistant, ... Tone: Professional.\n\n<no-follow-up rule>\n\n<cannot-transfer rule>\n\nRules: <2,739-char rules text>\n\nNo knowledge base content was retrieved for this message. Do not answer questions about the business ... say you don't have that information yet ...\n\n<website formatting rules>"},
  {"role": "user",      "content": "What is the visa process for Bali?"},
  {"role": "assistant", "content": "For **Bali**, Indian passport holders can obtain a **Visa on Arrival**. ..."},
  {"role": "user",      "content": "What is your cancellation policy for international trips?"}
]
```

---

## 3. KNOWLEDGE BASE / RAG

### Ingestion (`backend/routers/knowledge.py::upload_knowledge`)

- Input: a file (PDF or UTF-8 text) **or** pasted text. `_extract_text`: PDFs via `pdf_extract.extract_pdf_text` (pypdf, max 300 pages); anything else must decode as UTF-8 (`.txt` works). Limits: 10 MB file (`KNOWLEDGE_MAX_FILE_BYTES`), 200,000 pasted chars, 500 chunks per upload, **2,000 chunks per tenant across all agents**.
- Chunking `text_chunking.chunk_text(text, chunk_words=220, overlap_words=40)`:
  1. Split on boundaries: a blank line **or** a `----`/`====`/`____` divider line (`_BOUNDARY_RE`).
  2. `_merge_small_blocks(blocks, MIN_BLOCK_WORDS=30)`: accumulate neighbouring blocks until the buffer reaches 30 words.
  3. A block longer than 220 words falls back to a sliding word window (220 words, 40 overlap). Shorter blocks stay whole. So **chunk size is "one paragraph", typically 30–120 words**, not a fixed size.
  4. No heading is carried into the following blocks (see §10).
- Embedding: `embeddings.embed_texts(chunks)`, OpenAI `text-embedding-3-small`, batches of 200.
- Storage: one `KnowledgeChunk` row per chunk (`agent_id`, `tenant_id`, `source_name`, `text`, `embedding` JSON list, `embedding_model`). Re-uploading a file **adds** chunks (no replace); delete is per `source_name`.

Real example from the local DB (`travel_agency_knowledge.txt` → 32 chunks, 31–122 words each).

### Retrieval (`chat.py::_retrieve_knowledge`)

```python
chunks = list(db.scalars(select(KnowledgeChunk).where(
    KnowledgeChunk.agent_id == agent.id, KnowledgeChunk.tenant_id == agent.tenant_id)))
query_embedding = embed_texts([query])[0]
...
scored.sort(key=lambda item: item[1], reverse=True)
return [c for c, score in scored[:TOP_K_CHUNKS] if score >= MIN_RELEVANCE_SCORE]
```

- Pure **dense** retrieval; cosine similarity in Python over **every** chunk of the agent on **every** message. No keyword/BM25, no hybrid, no re-ranker, no MMR.
- `TOP_K_CHUNKS` = env, code default 3; **local `.env` = 5** (`.env.example` says 3).
- `MIN_RELEVANCE_SCORE` = env, code default 0.35; **local `.env` = 0.22**.
- Chunks embedded under a different model/dimension are skipped with a warning.
- **Query rewriting**: yes, but naive concatenation, not an LLM rewrite (`_build_retrieval_query`):

```python
context = history[-2:]
if not context:
    return message
context_text = " ".join(m["content"] for m in context)
return f"{context_text} {message}"
```

  The previous visitor message **and the previous full assistant answer** are prepended to the new question before embedding.
- Skipped entirely when required lead fields are still missing (`knowledge_chunks = [] if missing_lead_fields`).

### Nothing relevant found

`_retrieve_knowledge` returns `[]` → `_build_system_prompt` takes the `else:` branch and tells the model to say it "doesn't have that information yet" and offer to pass the question to the team. No fallback to "best chunk anyway", no second try with the raw question, no escalation, no logging.

### Isolation

Yes, per agent **and** per tenant: both `KnowledgeChunk.agent_id` and `.tenant_id` filters on every query (upload, list, delete, retrieval). One agent per channel per tenant (`uq_agents_tenant_channel`), so a tenant's agents don't see each other's chunks. `docs/TENANT_ISOLATION.md` describes the model.

### Logging / debugging of retrieved chunks

**Not found.** The only logger calls in this path are errors/warnings (embedding failure, stale-dimension chunks). No retrieved-chunk IDs, scores, or the final prompt are logged or stored, and the dashboard has no "show sources" view.

---

## 4. AGENT SETTINGS

Stored in the `agents` table (`models.Agent`), editable via `PATCH /api/agents/{id}` (`schemas.AgentUpdate`):

| Setting | Column | Used in the LLM call? |
|---|---|---|
| Name | `name` | Yes — `"You are {agent.name}, an AI assistant for a business."` |
| Tone of voice | `tone` (one of `TONES = Friendly, Professional, Casual, Formal, Enthusiastic`, `frontend/lib/agents.ts`; the API accepts any string ≤255) | Yes — `"Tone: {agent.tone}."` |
| System prompt | `rules` (UI label "System prompt (optional)") | Yes — `"Rules: {agent.rules}"` (single string, no length cap in the schema) |
| Business hours | `business_hours` (JSON) | **No.** Stored and returned by the API but referenced nowhere else (grep: only `models.py`/`schemas.py`). |
| Welcome message | `welcome_message` | Widget only (`/config` → first bot bubble); never sent to the LLM |
| Brand colour, avatar (preset or uploaded PNG data-URI), quick questions, lead-capture fields, allowed domains | `brand_color`, `avatar_preset`, `avatar_url`, `quick_questions`, `lead_capture_fields`, `allowed_domains` | Widget / lead flow; not in the prompt (lead fields only via the "missing field" block) |
| Setup flag | `setup_completed` | Dashboard UI only |

**Not found:** business name as a separate field (the tenant name is not injected; the agent is told only "a business"), contact details (phone/email/address), a configurable greeting for WhatsApp/Messenger/Instagram, a "fallback message" setting. Contact info can only reach the model if it is inside the knowledge file or the Rules text.

---

## 5. LEAD CAPTURE AND HUMAN HANDOFF

### Name → email → phone flow

- **Website widget: hard-coded in JavaScript, not LLM-driven.** `widget.js`: `leadCaptureFields` default `[name(text,required), email(email,required), phone(phone,required)]`, replaced by the agent's `lead_capture_fields` from `/config`. `startLeadCapture → askNextField → handleLeadAnswer` ask each field with scripted prompts (`fieldPromptText`), validate in the browser (`isValidEmail`, `normalizePhone`, `isValidName`, `looksLikeQuestion`), then `submitLeadAndFinish` POSTs `/api/leads/capture`. Capture starts on the **first message** (not on open), and that first message is replayed to `/api/chat` once capture finishes (`pendingOriginalMessage`).
- **Server re-validates** in `routers/leads.py::_validate_and_extract` using the same rules (`lead_validation.py`) and upserts `Lead` + `Conversation`; then `crm_outbox_service.enqueue_lead` queues a CRM event (only if the lead has a phone).
- **LLM-driven extraction (extra):** for every non-test message while `lead.stage != "Contacted"`, `chat._update_lead_intelligence` calls `ai_client.extract_lead_intelligence` (JSON-mode completion, `max_tokens=300`) to pull volunteered name/email/phone/custom fields and classify intent Hot/Warm/Cold into `lead.lead_score`. This runs on the website too, on the same request path, before the reply call.
- **LLM "missing fields" gate:** if required fields are still empty on the lead, `_build_system_prompt` adds the `LEAD CAPTURE — do this before anything else` block and **drops all knowledge retrieval for that turn**. On the widget this rarely triggers (capture happens first); it matters for WhatsApp/Messenger/Instagram, which have no form.

### Where leads are saved / why the Leads page may show 0

`leads` table (`models.Lead`), listed by `GET /api/leads?limit=100` filtered by `tenant_id` (`routers/leads.py::list_leads`). A lead row is created **only** by (a) `POST /api/leads/capture` (widget) or (b) `chat()` for non-test chats (and the Meta webhooks). Reasons the count shows 0:

1. **Dashboard "Test chat" never creates leads**: `chat()` does `if not is_test:` before creating a `Lead`, and test conversations use `channel="test"`.
2. **The widget is blocked unless the page's Origin is allowed.** `agent.allowed_domains` is `null` for the audited agent, so only `localhost`, `127.0.0.1` and the platform host are allowed (`widget_domains.is_origin_allowed`). Any other website gets HTTP 403 on `/config`, `/chat`, `/leads/capture`, and the widget removes itself. A non-browser call without an `Origin` header is also rejected (I reproduced this: capture returned 403).
3. The leads list and the sidebar badge are loaded once at page load (`refreshLeads` only runs from the Leads page's refresh button), so a lead captured after load doesn't update the badge.
4. The sidebar badge is `leads.length` of a list capped at 100.

State right now in the local DB: 1 lead (`website`, stage `New`, created 2026-10-07 15:44) and 1 conversation, so capture works when the widget runs from an allowed origin.

### Human handoff / notifications

- `handoff.py`: `requests_handoff(text)` matches `EXACT_PHRASES = {"agent","human","representative","support"}` (whole message only) or any of ~27 `REQUEST_PHRASES` ("talk to a human", "live agent", "customer service", …); `notify_handoff` emails the tenant owner via Gmail SMTP (`email_client.send_email`); reply `HANDOFF_REPLY`.
- **Only wired into Messenger and Instagram** (`routers/messenger.py`, `routers/instagram.py`), which then set `lead.stage = "Contacted"` and stop the AI for that conversation. **Not found** for the website widget or WhatsApp (by design, comments in `chat.py`).
- Out-of-credit email: `billing_service._notify_out_of_credit` (once, when the balance crosses 0).
- Contradiction to be aware of: the website prompt says "You cannot transfer ... to a human", while the sample system prompt (`SYSTEM_PROMPT_EXAMPLES`, "Travel agency") and the uploaded knowledge text tell the agent to "offer to connect them with a human agent".

---

## 6. RULE-BASED / HARD-CODED BEHAVIOUR

### Backend

| File | Exact string / logic |
|---|---|
| `routers/chat.py` `_build_system_prompt` | `"I don't have that information yet, but I can pass your question along to the team."` (suggested wording in the grounding rules) |
| same | `"No knowledge base content was retrieved for this message. Do not answer questions about the business, its products, policies, pricing, or services from general knowledge or assumptions — say you don't have that information yet and offer to pass the question along to the team."` |
| same | no-delayed-follow-up rule; website/WhatsApp "cannot transfer to a human" rule; `LEAD CAPTURE — do this before anything else` block; per-channel `_formatting_instructions` |
| `routers/chat.py` | `HTTPException` details: `"The assistant is busy, please try again shortly."`, `"The assistant is misconfigured."`, `"Could not reach the assistant. Try again shortly."`, `"The assistant had a problem replying. Try again shortly."` |
| `billing_service.py` | `OUT_OF_CREDIT_VISITOR_REPLY = "Sorry, this assistant is temporarily unavailable. Please contact the business directly."`; `OUT_OF_CREDIT_OWNER_DETAIL = "You're out of token credits. Add credits in Billing to keep your agents replying."` |
| `handoff.py` | `HANDOFF_REPLY = "Thanks — I've flagged this conversation for our team to follow up personally. They'll reach out as soon as they can."`; keyword sets `EXACT_PHRASES`, `REQUEST_PHRASES` |
| `routers/whatsapp.py` | `_OPT_OUT_KEYWORDS = {"stop","unsubscribe","cancel","end","quit"}`, `_OPT_IN_KEYWORDS = {"start","unstop","subscribe"}`, `_OPT_OUT_CONFIRMATION = "You've been unsubscribed and won't receive further messages here. Reply START to resume."` (note: a customer sending just "cancel" is opted out) |
| `lead_validation.py` | question-word list (`what, why, how, when, where, who, which, can, could, do, does, is, are, will, would`), email/phone/name regexes |
| `schemas.py` | `DEFAULT_LEAD_CAPTURE_FIELDS` (name/email/phone, all required) |

### Widget (`frontend/public/widget.js`)

- `DEFAULT_QUICK_QUESTIONS = ["What can you help me with?", "What are your business hours?", "How do I get started?"]` (used when the agent has none).
- Lead prompts: `"Could you share your <label>?"`, `"First, what's your <label>?"`, `"Thanks! What's your <label>?"`, `"And lastly, what's your <label>?"`, `" (optional — you can type \"skip\")"` (skip words: `skip, no, none, n/a`).
- Re-prompts: `"That doesn't look like a valid email address. Could you try again?"`, `"That doesn't look like a valid phone number. Could you try again?"`, `"That doesn't look like a valid <label>. Could you try again?"`, `"Happy to help with that in just a moment! First, could you share your <label>?"`.
- `"Thanks! How can I help you today?"` after capture when no message was pending.
- `"Say hello to start the conversation."` (empty state), `"Online · AI-Powered"`, `"Quick questions"`, placeholder `"Type a message..."`, `"Powered by Digidara"`, error bubble `"Could not reach the assistant. Please try again."`, fallback bot text `"..."`.
- Colour fallback `#4f46e5`, bot name fallback `"Assistant"`.

### Frontend (dashboard)

- `lib/agents.ts`: `TONES`, `SYSTEM_PROMPT_EXAMPLES` (Travel agency, Restaurant / cafe, Real estate, E-commerce store, Salon / spa).

**Not found:** keyword/intent routers for answering questions, if/else reply trees for business questions, hard-coded phone/email/contact text in replies. Business facts only come from the LLM + knowledge file.

---

## 7. LLM SETTINGS

- **Model**: `os.environ.get("CHAT_MODEL") or "gpt-4o-mini"` (`ai_client.py`).
- **max_tokens**: `MAX_RESPONSE_TOKENS` (env, default 600; 600 locally) for replies; fixed `300` for lead extraction. (`max_tokens`, not `max_completion_tokens`.)
- **temperature / top_p / penalties / seed**: **not found**: the API defaults apply (temperature 1.0).
- **Streaming**: not used. **Tool/function calling**: not found (`tools=`/`functions=` grep empty). Lead extraction uses `response_format={"type": "json_object"}`.
- History window: `MAX_HISTORY_MESSAGES` = 6 (about 3 exchanges). No summarisation.
- **Token counting / deduction** (`billing_service.py`):
  - Counts come from the provider's `response.usage` (`prompt_tokens` + `completion_tokens`), not an estimate. Reply tokens and lead-extraction tokens are both recorded.
  - `record_usage()` inserts a `TokenUsage` row (per agent/conversation) and runs `UPDATE tenants SET token_balance = token_balance - total` (atomic); it is committed together with the message. The balance can go slightly negative for the final reply.
  - New tenants get `TRIAL_TOKENS = 100_000` (`billing_plans.py`); top-ups via Razorpay credit `BillingTransaction.tokens`. `has_credit()` (balance > 0) is checked before each AI call on all four channels.
  - **Not counted/deducted:** embedding tokens for the query (every message) and for knowledge uploads. Only chat-completion tokens are billed.
  - The dashboard "100K tokens left" chip reads `GET /api/billing` → `balance_tokens`.

---

## 8. WIDGET

- **Embed**: a `<script>` tag (`frontend/lib/embed.ts::buildEmbedSnippet`) with `data-agent-id`, `data-widget-key`, `data-api-url`, `data-bot-name`, optional `data-color`, `data-welcome`. Supported but undocumented in the snippet: `data-position` (left/right), `data-width`, `data-height`, `data-quick-questions` (pipe-separated), `data-avatar-url`, `data-avatar-preset`.
- **Branding / greeting / quick questions**: initial values from `data-*`, then overwritten by `GET /api/widget/{id}/config` (`applyBranding`): colour (CSS rebuilt), name, avatar (preset SVG or uploaded image), `welcome_message`, lead fields, `quick_questions` (max 5, shown before the first message and hidden once the visitor sends something or during lead capture).
- **Markdown**: `renderBotHtml` after HTML-escaping: only `**bold**` and `-`/`*` bullet lists; headings, links, numbered lists, code, italics are not rendered. User text is inserted with `textContent`.
- **Typing indicator**: `#dg-typing` bouncing dots shown by `setLoading(true)` (input and send button disabled meanwhile).
- **Session handling**: `visitorId` random string in `localStorage` (`dg_visitor_<agent>`), 24 h inactivity TTL; `dg_lead_done_<agent>` flag; conversation redrawn on load from `/api/chat/history` (last 50 messages, website agents only, public but requires the visitor id).
- **Restart chat / new conversation button**: **not found**. The only way to reset is clearing `localStorage` or waiting out the 24 h TTL.
- Other: Escape closes the window; Enter sends, Shift+Enter newline; input `maxlength=2000` (API allows 4000).

---

## 9. SECURITY AND RELIABILITY

- **Auth**: self-hosted email/password (PBKDF2-SHA256, 260k iterations, `security.py`) + Google sign-in; HS256 JWT (7 days, `JWT_SECRET_KEY`=***). `tenant_id` always resolved from the DB user, never from the token or request. Tokens issued before a password reset are rejected (`password_changed_at`). The dashboard stores the JWT in a **JS-readable cookie** (`lib/auth.ts`: `document.cookie = "session_token=…; samesite=lax"`, no HttpOnly), so any XSS could steal it.
- **Public widget auth**: `widget_key` (per tenant, safe to expose) + per-agent allowed-domain check on the browser `Origin` (forgeable by non-browser clients; rate limiting is the backstop).
- **Secrets**: loaded from `.env`; `.env*` is git-ignored; CI rejects tracked env files. Channel tokens are Fernet-encrypted at rest (`WHATSAPP_TOKEN_ENCRYPTION_KEY`=***); CRM credentials likewise. OpenAI key `OPENAI_API_KEY`=***, Razorpay keys `***`.
- **Rate limiting** (`rate_limit.py`): in-memory fixed windows: chat 20/min/IP + 60/min/agent, leads 10/min/IP + 30/min/agent, history 30/min/IP, login 10/5 min/IP + 5/5 min/account, signup 5/5 min/IP, forgot-password 5/5 min/IP + 3/15 min/account. Single process only; `X-Forwarded-For`'s first hop is trusted (spoofable unless the proxy overwrites it).
- **Input validation**: Pydantic everywhere (`message` 1–4000 chars, `visitor_id` ≤255); knowledge upload size/chunk caps; server-side lead validation; avatar resized with Pillow.
- **Prompt-injection protection**: **not found** beyond the system prompt's grounding rules. Retrieved text and visitor text are not delimited or sanitised; there is no output filter or jailbreak check. Tenant isolation limits blast radius (a prompt can only reach that agent's own knowledge).
- **CORS**: `/api/chat*`, `/api/widget*`, `/api/leads*` answer with `Access-Control-Allow-Origin: <origin or *>` (needed for any customer site); everything else only for `localhost:3000`/`PUBLIC_APP_BASE_URL`/`FRONTEND_ORIGIN` with credentials. API sends CSP `default-src 'none'`, HSTS, `X-Frame-Options: DENY`, nosniff.
- **Error handling**: OpenAI errors mapped to 503/500/502 with generic messages (`chat.py`); messaging webhooks swallow AI failures and just don't reply; lead-intelligence and CRM failures never break delivery; webhook idempotency table prevents duplicate processing; Razorpay payments verified by HMAC signature and credited exactly once.
- Gaps: `routers/whatsapp.py::_verify_meta_signature` returns `True` when `META_APP_SECRET` is unset (fine for dev, dangerous if forgotten in production); Meta/Razorpay webhooks otherwise signature-checked.

---

## 10. PROBLEMS NOTICED

### The reported bug: "What is your cancellation policy for international trips?" → "I don't have that information"

**Most likely cause (confirmed with data): the retrieval query is polluted by the previous answer.** `_build_retrieval_query` prepends the previous visitor message *and the entire previous assistant reply* to the new question. In the real conversation the previous turn was the Bali visa answer, so the text actually embedded was ~516 characters about **Bali / visa on arrival / international** with the cancellation question tacked on the end.

I embedded both versions with the app's own `embed_texts`/`cosine_similarity` against the 32 stored chunks (local settings: top-k 5, threshold 0.22):

| Query embedded | Cancellation chunk `[18]` ("7. CANCELLATION AND REFUND POLICY" + domestic rules) | International refund chunk `[13]` | Result |
|---|---|---|---|
| The question alone (57 chars) | **0.659, rank 1** | 0.553, rank 3 | both retrieved → correct answer possible |
| Question + previous exchange (what the code does) | 0.419, **rank 11** | 0.411, **rank 12** | neither is in the top 5 → `[]` → "no knowledge retrieved" prompt → "I don't have that information" |

The top results for the polluted query were `INTERNATIONAL PACKAGES` (0.621), `ADD-ONS` (0.543), `THAILAND` (0.498), `Best time to visit Bali` (0.473)… i.e. the retriever answered "what was the last topic" instead of "what is being asked".

Contributing causes, in order:

1. **Concatenation "query rewriting"** (above). The comment justifies it for short follow-ups like "Are you open on Saturday?", but it hurts every *topic change* and the long assistant reply dominates the vector.
2. **The policy is split across two chunks and the international half has no heading.** `chunk_text` splits on blank lines; the international refund block (41 words ≥ `MIN_BLOCK_WORDS=30`) stays separate from `7. CANCELLATION AND REFUND POLICY` (46 words). Chunk `[13]` is just `International packages: - 45 days or more before departure: 85% refund …` with no "cancellation" in it, so it embeds weakly for that question even in the good case (0.553). Chunk `[18]` only holds the domestic rules.
3. **All-or-nothing prompt.** When top-k filtering returns nothing, the prompt forbids answering from "general knowledge" and tells the model to say it doesn't have the information, so one retrieval miss becomes a confident "I don't know" (no raw-question retry, no fallback to the best chunk, no keyword match for "cancellation").
4. **Config drift**: `.env.example` has `TOP_K_CHUNKS=3`, code default threshold 0.35 (it's 5 / 0.22 in the local `.env`); with the code defaults the bad query would miss even more easily.
5. No logging of retrieved chunks, so this is invisible in production.

Not the cause (checked): the chunk exists and is embedded with the current model (all 32 rows `text-embedding-3-small`), the agent/tenant filters match, and credits were not exhausted.

### Other bugs and risks

- **Extra LLM call per website message**: `_update_lead_intelligence` runs on every non-test message (when stage ≠ Contacted), sequentially before the reply, roughly doubling cost and latency. It is also the only reason leads get scored on the website.
- **Retrieval cost scales linearly**: every message loads all of the agent's chunks (JSON embeddings) and does a numpy conversion per chunk; up to 2,000 chunks per tenant. No index, cache or ANN search.
- **Embedding spend unbilled/unmetered**: query embeddings and uploads aren't counted against the token balance.
- **No streaming**; one worker; synchronous `def` endpoints calling the OpenAI SDK (each request occupies a thread for the full LLM time).
- **In-memory rate limiter / idempotency assumptions** break with more than one worker or instance.
- **`business_hours` is stored but never used**, so agents can't answer or behave by opening hours unless the text is in the knowledge file.
- **Conflicting handoff behaviour** (prompt forbids it, sample prompt/KB invite it); handoff only exists on Messenger/Instagram.
- **WhatsApp "cancel"** is an opt-out keyword: a customer typing just "cancel" about a booking gets unsubscribed.
- **Dashboard test chat ≠ real widget**: it skips lead gating, intelligence, origin checks and handoff, and uses `channel="test"`, so it can pass while the live widget behaves differently (and it creates no leads).
- **JWT in a JS-readable cookie**; CSP uses `'unsafe-inline'` for scripts.
- **Generic "upload replaces" semantics missing**: re-uploading the same file duplicates chunks.
- **Unsupported/limited input**: `.docx` etc. fail with "Unsupported file type"; scanned PDFs yield no text.
- **Compose/README mismatch** (no MySQL service, env var name drift).
- **Widget gaps vs a production chatbot**: no restart/new-chat button, no streaming, minimal markdown, no file/attachment support, no feedback (👍/👎), no transcript email, no offline/business-hours banner, no multi-language handling beyond what the model does, widget CSS not themeable beyond one colour.
- **Missing production pieces**: no retrieval/prompt logging or evaluation set, no source citations, no conversation viewer in the dashboard (messages are stored but only leads are listed), no alerting on failures, no backups/monitoring in repo, CRM sync is manual-trigger only (`POST /api/leads/sync-crm`, no scheduler).

---

## Open questions

1. Where is production hosted and which `.env` values (model, `TOP_K_CHUNKS`, `MIN_RELEVANCE_SCORE`) does it use? (Only the local `.env` was inspected.)
2. Which exact knowledge file and settings were active when the cancellation question failed? I reproduced the failure with the file and settings currently in the local DB (same text, 32 chunks, same agent), but not the original run.
3. Is a non-default `CHAT_MODEL` set in production? It is empty locally (→ `gpt-4o-mini`).
4. Intended handoff behaviour for the website widget (the prompt says it is impossible, the sample prompt/KB say to offer it).
5. Should `business_hours` influence replies? It is collected/stored but unused.
6. Should embeddings (query + upload) count toward the token balance?
7. Does the production proxy overwrite `X-Forwarded-For`? (Rate limiting trusts the first hop.)
8. Is `META_APP_SECRET` set in production? (Webhook signature verification is skipped when it is empty.)
