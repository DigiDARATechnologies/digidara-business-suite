# DigiDARA AI Powered CRM — Security & Tenant-Isolation Audit

Synthesized from `BACKEND_RAW_NOTES.md` §11, `DATABASE_INVENTORY.md` (sensitive-field summary),
and `CRM_SCREEN_INVENTORY.md` (permission-gating notes). This is static code/config analysis
only — no destructive testing was performed, per audit rules. Findings are ordered most-severe
first.

---

## CRITICAL

### 1. Hardcoded fallback secret keys
- **Component**: `backend/config.py:25-26`
- **Evidence**: `SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret")`,
  `JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "dev-jwt-secret")`.
- **Impact**: If these env vars are unset in any real deployment, the Flask session secret and
  JWT signing key are the literal, publicly-visible-in-source strings `dev-secret`/
  `dev-jwt-secret`. Anyone with read access to the repository (which is effectively "anyone,"
  since this is the exact string shipped in the file) could forge a valid JWT for any user id
  against a deployment that forgot to set these env vars.
- **Recommended fix**: Fail fast at startup (`raise` / refuse to boot) if `SECRET_KEY` or
  `JWT_SECRET_KEY` is unset or matches the known dev default, rather than silently falling back
  to a public string.

### 2. No rate limiting anywhere
- **Component**: entire `backend/` — confirmed no `flask-limiter` dependency, no custom
  throttling middleware/decorator.
- **Evidence**: `BACKEND_RAW_NOTES.md` §11.
- **Impact**: `POST /api/auth/login` can be brute-forced at unlimited request rate (the OTP
  step has its own attempt/resend counters, but the *password* check that precedes it does not).
  Any other endpoint is likewise unthrottled, exposing the app to credential stuffing and
  resource-exhaustion patterns.
- **Recommended fix**: Add `flask-limiter` (or equivalent) at minimum on `/api/auth/login`,
  `/api/auth/verify-otp`, `/api/auth/resend-otp`, and ideally globally with generous defaults.

### 3. `bot_updated.py` admin UI has no authentication
- **Component**: `bot_updated.py` — `/admin`, `/admin1`, `/whatsappaichatbot`,
  `/whatsapp_ai_chatbot` routes.
- **Evidence**: `BACKEND_RAW_NOTES.md` §11 — these routes serve `admin.html` with no auth check
  of any kind.
- **Impact**: Anyone who discovers the URL can load the bot's admin dashboard shell. Its
  data-fetching calls are separately gated by a shared secret (see finding #4), which limits
  actual data exposure, but the UI shell itself — and whatever it reveals about internal
  structure — is fully public.
- **Recommended fix**: Require authentication on these routes, not just on the API calls they
  make.

### 4. Weak, guessable shared-secret gating on `bot_updated.py` operational endpoints
- **Component**: `bot_updated.py` — `/send-summary`, `/stats`, `/api/chats`,
  `/api/chats/download`, `/api/upload-knowledge`, `/api/knowledge-status`.
- **Evidence**: Gated by `request.args.get("secret") != SUMMARY_SECRET`, default value
  `"digidara123"` (`BACKEND_RAW_NOTES.md` §11). Comparison uses plain `!=`, not
  `hmac.compare_digest` (timing-attack surface — low practical severity given network jitter,
  but still substandard practice), and the secret is passed as a **URL query string**, which
  gets written to web-server/proxy access logs.
- **Impact**: A deployment that leaves the default secret unset (or a secret discoverable via
  server logs) exposes chat data download, knowledge-base upload (see finding #7), and summary
  triggers to anyone.
- **Recommended fix**: Require the secret as a header (not query string), compare with
  `hmac.compare_digest`, and refuse to boot on the default placeholder value in production.

### 5. `bot_updated.py` inbound Meta webhook signature not verified
- **Component**: `bot_updated.py::POST /webhook` (the receiver for inbound WhatsApp messages).
- **Evidence**: Only the `GET /webhook` handshake verifies `hub.verify_token`; the `POST`
  receiver never checks Meta's `X-Hub-Signature-256` HMAC header (`BACKEND_RAW_NOTES.md` §4/§11).
- **Impact**: Anyone who can reach the endpoint and construct a WhatsApp-shaped JSON payload can
  have it processed as if it came from Meta — including feeding fabricated "customer messages"
  into the AI classifier and lead-push pipeline. Message-id deduplication (`claim_inbound_message`)
  limits *replay*, but does not authenticate the sender.
- **Recommended fix**: Verify `X-Hub-Signature-256` against the app secret on every inbound POST.

---

## HIGH

### 6. Campaign "send" fabricates engagement metrics instead of measuring them
- **Component**: `backend/routes/campaigns.py::send()`.
- **Evidence**: `opened_count = int(sent_count * 0.42)`, `reply_count = int(sent_count * 0.12)` —
  fixed percentages, not measurements (`API_INVENTORY.md` campaigns section,
  `BACKEND_RAW_NOTES.md` §3). No WhatsApp/Email provider is ever actually called.
- **Impact**: This is a **trust/integrity issue, not a classic vulnerability**, but it belongs in
  a security-adjacent audit because it means the product silently misrepresents real-world
  outcomes to its users (a business owner believes messages were sent and read at a 42% rate,
  when none were transmitted at all) — a serious business-integrity risk if discovered by a
  customer, and a compliance concern if "campaign sent" is ever relied upon for opt-in/consent
  recordkeeping.
- **Recommended fix**: Either implement real sending + real metrics, or clearly label the feature
  as non-functional/simulated until it is.

### 7. Prompt-injection surface in `bot_updated.py` knowledge-base upload
- **Component**: `bot_updated.py::upload_knowledge()`.
- **Evidence**: Accepts `.txt`/`.pdf`/`.docx`, extracts text, truncates to 8000 chars, **feeds
  the raw extracted text into an LLM prompt and writes the LLM's output directly to
  `knowledge.txt`** (full replace, not merge) — this file becomes the chatbot's entire knowledge
  base (`BACKEND_RAW_NOTES.md` §11).
- **Impact**: An attacker who has (or brute-forces/discovers) the shared secret from finding #4
  can upload a crafted document designed to manipulate the LLM's output and fully overwrite the
  bot's knowledge base, potentially poisoning every future customer-facing answer.
- **Recommended fix**: Sanitize/validate LLM output before writing to the knowledge file; merge
  rather than full-replace; require stronger auth than a single shared secret for this endpoint.

### 8. No self-service password recovery
- **Component**: `backend/routes/auth.py` (absence).
- **Evidence**: Only `POST /api/auth/change-password` exists, requiring the current password;
  there is no "forgot password" flow, and no admin-resets-another-user's-password endpoint
  (`PUT /api/employees/<id>` doesn't accept a `password` field) — `BACKEND_RAW_NOTES.md` §1.
- **Impact**: This is primarily an operational gap (a locked-out user has no recovery path
  through the product), but it also means there is no established, auditable password-reset
  flow to harden later — any future addition needs care (token expiry, single-use, rate limiting)
  since none of that groundwork exists today.
- **Recommended fix**: Product decision needed; if added, implement with short-lived signed
  tokens delivered out-of-band (email/WhatsApp), single-use, rate-limited.

### 9. Unencrypted secrets at rest
- **Component**: `company_settings.whatsapp_api_token`, `gmail_app_password`,
  `google_review_api_key`; `integrations.config` (JSON).
- **Evidence**: `DATABASE_INVENTORY.md` sensitive-field summary — all stored in plaintext; the
  `SECRET_FIELDS` set is used only to avoid overwriting a saved secret with blank input, not to
  encrypt it. `GET /api/settings/integrations` correctly avoids echoing the raw value back
  (booleans only), which is good API hygiene, but the DB storage itself is unencrypted.
- **Impact**: Any database-level compromise (backup leak, SQL injection elsewhere, insider
  access) exposes live WhatsApp/Gmail/Google API credentials directly.
- **Recommended fix**: Encrypt these columns at rest (application-level envelope encryption or
  DB-level column encryption), keyed by a secret outside the database itself.

### 10. Full LLM prompt logs retained indefinitely, including lead PII
- **Component**: `ai_followup_prompt_logs.prompt`/`.response`.
- **Evidence**: LONGTEXT, no retention/pruning job — contrast with `ai_interactions`, which *is*
  actively pruned (`DATABASE_INVENTORY.md`, `BACKEND_RAW_NOTES.md` §11).
- **Impact**: Full LLM prompts (including lead notes and conversation context) accumulate
  unbounded, unencrypted, forever — a growing PII-retention/data-minimization liability and a
  larger blast radius if the database is ever compromised.
- **Recommended fix**: Add the same retention/pruning discipline already applied to
  `ai_interactions`.

---

## MEDIUM

### 11. No server-side maximum size check on document uploads
- **Component**: `backend/routes/customers.py::add_document`.
- **Evidence**: `file_size` is a trusted client-reported integer, never validated against
  `len(content_base64)`; content stored directly in a `LONGTEXT` column with no server-enforced
  cap (`BACKEND_RAW_NOTES.md` §11, `DATABASE_INVENTORY.md`).
- **Impact**: A malicious or buggy client could upload an arbitrarily large "document" and
  degrade database performance/storage.
- **Recommended fix**: Enforce a real server-side size limit before accepting the upload.

### 12. Weak/guessable hardcoded fallbacks in `bot_updated.py`
- **Component**: `bot_updated.py` — `VERIFY_TOKEN` default `"digidara_webhook_2026"`,
  `DB_PASSWORD` fallback (a real-looking hardcoded MySQL password), `OWNER_NUMBER` default
  hardcoded phone number.
- **Evidence**: `BACKEND_RAW_NOTES.md` §11 (values truncated in that report per audit
  instructions).
- **Impact**: A deployment relying on defaults could go live with a guessable webhook-verify
  token, a real fallback DB password committed to source, and silent alerts to a hardcoded
  third-party phone number.
- **Recommended fix**: Remove real-looking credential fallbacks from source entirely; require
  explicit env configuration with no default for anything secret.

### 13. `saved_views` permission gate hardcoded to the `leads` page
- **Component**: `backend/routes/saved_views.py`.
- **Evidence**: All three routes gate on `permission_required("leads","view")` regardless of the
  `module` a saved view is actually for (`BACKEND_RAW_NOTES.md` §1, `API_INVENTORY.md`).
- **Impact**: Low severity (always additionally scoped to `user_id`) — a user without
  `leads.view` cannot save/list views for a module they otherwise have legitimate access to. An
  authorization *inconsistency*, not a data-exposure hole.
- **Recommended fix**: Gate by the view's actual `module` field.

### 14. Table/column names interpolated into raw SQL in two internal helpers
- **Component**: `backend/routes/external_sources.py::fetch_table_rows`,
  `backend/app.py` startup migration helpers.
- **Evidence**: `f"SELECT * FROM \`{table_name}\` ..."`-style strings — but in both cases the
  table/column names come from a fixed Python dict (`WEBSITE_TABLES`) or `SHOW COLUMNS`
  introspection against that fixed set, never from an HTTP request parameter
  (`BACKEND_RAW_NOTES.md` §11). **No injection point was found** — flagged here only as a code
  pattern worth a comment/guard so a future change doesn't accidentally make it user-controllable.
- **Recommended fix**: Add an explicit allow-list assertion at the point of string interpolation,
  as defense-in-depth against future modification.

### 15. Sensitive data in application logs
- **Component**: `bot_updated.py` (message bodies, phone numbers logged at INFO level).
- **Evidence**: `BACKEND_RAW_NOTES.md` §11.
- **Impact**: Customer message content and phone numbers land in log files/stdout without
  redaction — normal for debugging, but a real exposure surface if logs are shipped anywhere
  less trusted than the app server itself.
- **Recommended fix**: Redact/truncate message bodies and PII in production log level.

---

## LOW

### 16. Stateless JWT logout / no token revocation
- **Component**: `POST /api/auth/logout`.
- **Evidence**: No-op; a stolen access token remains valid until its 15-minute expiry
  (`API_INVENTORY.md`).
- **Impact**: Low, given the short 15-minute access-token lifetime, but worth noting as a gap if
  that lifetime is ever extended.
- **Recommended fix**: Consider a short-lived denylist (Redis or DB) for immediate revocation
  needs (e.g., a compromised-device report).

### 17. `otp_secret` column exists but is dead/unused
- **Component**: `users.otp_secret`.
- **Evidence**: Declared in the model and schema, never read or written anywhere
  (`BACKEND_RAW_NOTES.md` §1). Not itself a vulnerability, but dead schema surface that could
  confuse a future contributor into thinking TOTP is supported when it isn't.
- **Recommended fix**: Remove the column, or actually wire it up if TOTP is a planned feature.

---

## RBAC / Authorization — what's actually solid

For balance: the core permission system is genuinely well-built and should **not** be
mischaracterized by the findings above. Two independent, consistently-applied layers —
page/action permission (`permissions.py` + `RolePermission`) and row-level scoping (per-module
`scoped()` helpers) — cover essentially every mutating and data-returning route in the
application (verified by the backend agent reading every route in every file). The
`ai_copilot.py` AI layer independently re-checks authorization twice more (`scoped_query()` and a
post-dispatch `unavailable` check). Password hashing (`pbkdf2:sha256`), OTP digesting
(HMAC-SHA256 + constant-time compare), and the inbound lead webhook's HMAC signature verification
(±300s clock-skew window, `hmac.compare_digest`) are all implemented correctly.

---

## CORS

`backend/app.py::create_app()` builds an explicit allow-list (`localhost:5173`/
`127.0.0.1:5173` + `CORS_ORIGINS` env var), applied only to `/api/*` — not a wildcard `*`, a
reasonable configuration contingent on correct production configuration.

---

## Employee hard-delete referential integrity

Worth noting as a *positive* security-adjacent finding: `DELETE /api/employees/<id>` performs a
genuinely thorough hard delete, walking ~15 related tables to null/reassign foreign keys before
deleting the user and their purely-personal rows, confirmed by `tests/test_employee_deletion.py`
— this avoids the common failure mode of orphaned records or FK-constraint crashes on user
deletion.

---

## Summary by severity

| Severity | Count | Items |
|---|---|---|
| Critical | 5 | Hardcoded secret-key fallback, no rate limiting, bot admin UI unauthenticated, weak bot shared-secret, bot webhook signature not verified |
| High | 5 | Fake campaign metrics, prompt-injection surface in bot knowledge upload, no password recovery, unencrypted secrets at rest, unbounded PII prompt logs |
| Medium | 5 | No document-size cap, hardcoded bot credential fallbacks, saved_views permission mismatch, raw-SQL table-name interpolation (currently safe), sensitive data in logs |
| Low | 2 | No JWT revocation on logout, dead `otp_secret` column |
