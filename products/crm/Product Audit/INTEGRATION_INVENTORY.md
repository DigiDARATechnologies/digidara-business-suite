# DigiDARA AI Powered CRM — Integration Inventory

Synthesized from `BACKEND_RAW_NOTES.md` §4/§5/§8. Only integrations with **working code found in
the repository** are listed. "Named but not implemented" items are called out explicitly per
the audit's critical rule.

---

## Communication

### Meta WhatsApp Cloud API — CRM side
- **Purpose**: Outbound text + template messages (lead ack, staff assignment, customer
  conversion welcome, communication, AI follow-up, login OTP).
- **Implementation**: `backend/services/whatsapp_service.py` — POSTs to
  `{api_url}/{phone_number_id}/messages`, `api_url` default `https://graph.facebook.com/v19.0`,
  bearer-token authenticated.
- **Auth**: Bearer token, resolved via layered fallback: env config → `Integration.config` JSON
  → `CompanySettings` row (configurable from Settings UI).
- **Bulk capable**: Yes, up to 200 recipients/call (`POST /api/communication/bulk-whatsapp`),
  sequential HTTP calls (no Meta batch API used).
- **Templates**: Yes — multiple named, configurable templates.
- **Inbound webhook on CRM side**: **None.** The CRM never receives WhatsApp delivery
  status/replies directly.
- **Production readiness**: Functional; delivery/read-status is not tracked back into
  `MessageLog` at all (fire-and-log-immediate-HTTP-response only).

### Meta WhatsApp Cloud API — standalone bot (`bot_updated.py`)
- **Purpose**: Full inbound/outbound WhatsApp conversation handling, AI-classified lead capture,
  daily digest summaries.
- **Implementation**: Separate Flask app (own port, own MySQL DB `digidara_bot`), own webhook
  (`GET`/`POST /webhook`), `graph.facebook.com/v18.0`.
- **Integration with CRM**: Network-only, two paths — (1) CRM reads the bot's DB directly via a
  second `pymysql` connection for "WhatsApp sessions" UI; (2) bot pushes leads into CRM via
  `POST /api/integrations/leads`, HMAC-SHA256 signed, matched on both ends (confirmed by
  `tests/test_whatsapp_bot_crm_push.py`).
- **Auth**: Bearer token (Meta side); HMAC request signing (CRM push side).
- **Webhook signature verification**: **Meta→bot inbound webhook is NOT verified**
  (`X-Hub-Signature-256` header ignored) — see `SECURITY_AUDIT.md`.
- **Production readiness**: Functional but architecturally a separate deployable; not managed by
  the CRM's deployment/config surface at all.

### Gmail SMTP
- **Purpose**: Transactional email (lead ack copies, customer welcome, review requests,
  follow-ups, meeting invites, workflow `send_email` actions).
- **Implementation**: `backend/services/email_service.py`, Python stdlib `smtplib`
  (not a transactional-email API/provider like SendGrid/SES).
- **Auth**: Gmail app-password, layered config fallback (env → `Integration` → `CompanySettings`).
- **Failure handling**: Returns `{"ok": False, "skipped": True}` rather than raising when
  unconfigured — callers never 500 due to missing email config.
- **Production readiness**: Functional for low/moderate volume; using a personal Gmail SMTP
  relay (rather than a dedicated transactional provider) is a scalability/deliverability
  constraint worth flagging for production email volume.

### SMS
- **NOT FOUND.** No SMS provider (Twilio, MSG91, etc.), no SMS route, no SMS model field. SMS is
  absent from the product entirely, despite being commonly expected in this CRM category.

### Voice / Calling
- **NOT FOUND.** No outbound/inbound calling, no call recording, no transcription, no voice
  provider (Twilio Voice, Exotel, etc.) anywhere in the repository.

### Calendar sync (Google Calendar / Outlook)
- **NOT FOUND.** `MeetingInvite` exists as a model, but a "meeting invite" in this system is a
  WhatsApp/Email message containing a location string — not a real calendar event created via
  any calendar API.

---

## AI

### Groq (LLM)
- **Purpose**: AI Chat planner+synthesis, lead scoring overlay, communication summarization,
  AI follow-up message generation.
- **Implementation**: `from groq import Groq`, pinned dependency in `backend/requirements.txt`.
- **Auth**: `GROQ_API_KEY` env var; graceful degrade to deterministic logic when unset.
- **Models**: `openai/gpt-oss-120b` (default, Groq-hosted OSS model — not literal OpenAI API),
  with a fallback chain and a remap table for two retired Groq model ids. See
  `AI_CRM_CAPABILITY_AUDIT.md` for the full model inventory and an inconsistency where one
  code path's hardcoded fallback model id is itself retired and unmapped.
- **Production readiness**: Functional; the unmapped retired-model fallback in
  `generate_followup_message()` is a real latent bug for a fresh default-config install.

### OpenAI GPT-4o + local Ollama — standalone bot (`bot_updated.py`)
- **Purpose**: The WhatsApp bot's own chat classification and daily-digest generation.
- **Implementation**: Raw `http.client` HTTPS calls to `api.openai.com` (primary), local Ollama
  `llama3.2:3b` (fallback if OpenAI unset/fails).
- **Scope**: Entirely within the standalone bot process — not callable from, or visible to, the
  CRM application or its AI Chat.

---

## Business Data

### Google Places API (Place Details)
- **Purpose**: Pull a customer's matching Google review (rating, text) into the CRM.
- **Implementation**: `services/google_reviews_service.py::find_customer_review()` —
  `https://maps.googleapis.com/maps/api/place/details/json`, configured `place_id`/`api_key`,
  fuzzy name-matching to a specific review.
- **Auth**: API key, configurable via Settings UI.
- **Endpoints**: `GET`/`POST /api/customers/<id>/sync-review`, `/send-review`.
- **Production readiness**: Functional, working integration.

### Separate marketing-website MySQL database
- **Purpose**: Pull leads from a company website's own database (`chat_users`,
  `contact_inquiries` tables) into the CRM.
- **Implementation**: `routes/external_sources.py::sync_website_leads()`, direct `pymysql`
  connection (`WEBSITE_DB_*` env vars), `SHOW COLUMNS` introspection, heuristic column-alias
  mapping.
- **Auth**: DB credentials (env vars); no HMAC/signature layer (this is a pull, not a push).
- **Production readiness**: Functional and defensively written, but tightly coupled to two
  specific named table shapes with heuristic column guessing — fragile if the website schema
  changes.

### Generic outbound webhook receiver framework
- **Purpose**: Any external system can push a lead into the CRM using the same signed-request
  contract as the WhatsApp bot.
- **Implementation**: `routes/integrations.py`, HMAC-SHA256 (`X-CRM-API-Key`/`X-CRM-Timestamp`/
  `X-CRM-Signature`), source allow-list (`INTEGRATION_ALLOWED_SOURCES`, default
  `whatsapp,chatbot,website,google_form`).
- **Note on "google_form"**: allow-listed with a default source-system mapping, and exercised in
  `tests/test_google_form_lead_integration.py` as an *inbound payload shape* — but there is **no
  code anywhere that calls out to the Google Forms/Sheets API**. This is a receiving contract a
  Google Form → Apps Script → webhook pipeline could target from *outside* this repo; it is not
  itself a Google Forms integration.
- **Production readiness**: The receiving contract (signature verification, replay-window check)
  is solid and genuinely implemented.

---

## Payment

**NOT FOUND.** No Stripe, Razorpay, PayPal, Paddle, or any other payment gateway SDK in either
`backend/requirements.txt` or `frontend/package.json`. No payment route, no payment webhook.
`Lead.deal_value`/`Customer.value` are plain integers used for reporting deal size — not a
payments integration of any kind.

---

## Storage

**NOT FOUND (external).** No S3/Cloudinary/Google Drive/object-storage SDK anywhere. Uploaded
customer documents are stored as base64 text directly in a MySQL `LONGTEXT` column
(`customer_documents.content_base64`) — see `SECURITY_AUDIT.md` for the associated risk (no
size cap, no virus/type scanning).

---

## Other Business Integrations

**NOT FOUND**: Slack, Zoom, Zapier, Make, Microsoft 365/Teams, generic outbound-webhook
*sending* (only inbound receiving exists), any calendar provider.

---

## Summary Table

| Integration | Provider | Direction | Status | Production Readiness |
|---|---|---|---|---|
| WhatsApp (CRM) | Meta Cloud API | Outbound only | IMPLEMENTED | Functional; no delivery-status webhook |
| WhatsApp (bot) | Meta Cloud API | Bidirectional | IMPLEMENTED | Functional; inbound webhook unverified (security gap) |
| Email | Gmail SMTP | Outbound only | IMPLEMENTED | Functional; personal-SMTP scalability limit |
| SMS | — | — | NOT FOUND | — |
| Voice | — | — | NOT FOUND | — |
| Calendar sync | — | — | NOT FOUND | — |
| LLM (CRM) | Groq | — | IMPLEMENTED | Functional; one unmapped retired-model fallback bug |
| LLM (bot) | OpenAI + Ollama | — | IMPLEMENTED | Functional, isolated from CRM |
| Google Reviews | Google Places API | Inbound | IMPLEMENTED | Functional |
| Website leads | Direct MySQL (external DB) | Inbound (pull) | IMPLEMENTED | Functional but fragile/heuristic |
| Inbound lead webhook | Custom HMAC contract | Inbound (push) | IMPLEMENTED | Solid signature verification |
| Payment | — | — | NOT FOUND | — |
| Object storage | — | — | NOT FOUND | — |
| Slack / Zapier / Make / Zoom | — | — | NOT FOUND | — |
