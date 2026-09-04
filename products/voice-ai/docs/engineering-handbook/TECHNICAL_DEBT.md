# DigiDARA — Technical Debt

This document lists known debt honestly, including debt discovered but not yet resolved. Nothing here should be read as an emergency — most of it is appropriate debt for a system at this stage — but all of it should be visible rather than tribal knowledge.

## Current Debt

The previously tracked P0 gaps for a pinned backend manifest and continuous integration were closed on 2026-08-05. Account lockout and the audited organization-scoped application data boundary were closed on 2026-08-06. Direct backend dependencies are pinned in `app/requirements.txt`; `.github/workflows/ci.yml` installs them and runs the backend suite plus the locked frontend build on every push and pull request.

### Signup abuse controls are still missing (payment entitlements, per-tenant credentials, RBAC, and knowledge isolation are now done — this section previously listed all of these as open; verified against the code and git history on 2026-08-27)
Authenticated tenant data is organization-scoped. Open registration can create a workspace and first admin atomically, and login selects by workspace ID, including when the same email exists in multiple organizations. **Since resolved, no longer debt:** provider credentials are per-tenant and encrypted (`tenant_credentials_service.py`, commit `c3d4789`), knowledge-base content is per-organization (`memory_kb.py`'s per-org BM25 corpus, backed by `knowledge_chunks`), RBAC has a real admin/agent split enforced via `current_user`/`current_admin` across call/customer/campaign/lead-score routes (commit `d047398`), signup/login are per-IP rate-limited (`@limiter.limit(...)`, same commit), and Razorpay subscription billing with per-call quota enforcement gates calling itself (`entitlement_service.py`, commit `cfe2172`). **Still actually open:** registration has no email verification, CAPTCHA, or other bot/abuse prevention, and no suspension/recovery lifecycle beyond account lockout. **Risk:** anyone can script-create unlimited free workspaces (each gets a trial period before the quota gate bites), which is a cost/abuse vector distinct from the now-closed "can a customer operate isolated credentials/content" question. **Cleanup:** add registration-time abuse controls (rate limiting alone doesn't stop distributed signups) before public, unauthenticated signup exposure. **Priority: P1 before public signup exposure; not blocking a single known/trusted tenant going live.**

### Frontend dependency security advisories require planned major upgrades
The locked frontend install currently reports five npm advisories (three moderate and two high). The remaining affected dependency chains include Vite/esbuild and React Router; npm's available remediations require major-version upgrades, so `npm audit fix --force` was deliberately not applied during CI hardening. **Risk:** the Vite findings primarily affect the local development server, while the React Router advisory class can affect client-side navigation. **Cleanup:** schedule tested Vite 8 and React Router 7 upgrades, then rerun the production build and application navigation/login regression checklist. **Priority: P1 before exposing a shared development server or commercial frontend.**

### Ephemeral development ingress (Cloudflare Quick Tunnels)
The public webhook URL Plivo calls back to is a `trycloudflare.com` hostname that changes every time the tunnel process restarts. **Risk:** already caused one live call-creation failure (`ValidationError`) traced to a stale hostname in `.env`. Not viable for any non-local environment. **Cleanup:** provision a stable ingress before any non-local deployment. **Priority: P0 for any non-local environment; not urgent for pure local development.**

### `google_sheets_service.update_sheet_feedback` has no fallback and fails loudly without `credentials.json`
By design, this is the *correct* failure mode (loud, not silent), but it means bulk-campaign status write-back is entirely dependent on a single developer's local credential file today, with no per-environment provisioning process. **Risk:** cannot fully validate or run bulk-campaign auto-progression outside whichever machine happens to have `credentials.json`. **Cleanup:** provision per-environment service-account credentials. See [ENGINEERING_ROADMAP.md](#) Epic D. **Priority: P0 before any real bulk-campaign run.**

### `language_switch` intent detection is ASCII-substring-only
`openai_realtime.py`'s `if latest_intent == "language_switch": response_language = "english" if "english" in text.casefold() else "tamil"` only ever detects the literal ASCII word "english" in the (possibly Tamil-script) transcript text. A Tamil-script request to switch to English (e.g., using the Tamil word for "English") would fall through to the `else` branch and incorrectly stay/default to Tamil. **Risk:** low-frequency but real misclassification of an explicit customer request. **Cleanup:** detect Tamil-script language-name words alongside the ASCII check. **Priority: P2** — this is a narrow, well-understood, low-blast-radius gap, not urgent relative to the P0 items above.

### Legacy/exploratory code paths retained alongside the active production path
`app/services/twilio_service.py`, `app/api/conversation_relay.py`, and most of `app/livekit_agent/` are not part of the confirmed active production call flow (Plivo + OpenAI Realtime), per the direct trace in `IMPLEMENTATION_REPORT.md`. **Exception, confirmed 2026-08-27:** `app/livekit_agent/memory_kb.py` is not dead — its `search()`/`get_fast_context()` are the live per-organization BM25 knowledge-base retrieval, imported directly by `openai_realtime.py` and called on every turn. Everything else in that folder is genuinely inactive; this one file just never got moved out when the LiveKit path was retired. **Risk:** a new engineer could reasonably mistake one of these for the active path and spend time modifying dead code (or, worse, mistake `memory_kb.py` itself for dead code and break live retrieval). **Cleanup:** either explicitly mark the genuinely-dead modules as archived/exploratory in-code, or move `memory_kb.py` out of `app/livekit_agent/` into a neutral location (e.g. `app/services/`) so the folder boundary stops being misleading. **Priority: P2** — no functional risk today, but a documentation/clarity risk that compounds as the codebase grows.

### Raw SQL duplication across similar CRUD functions
`get_customer_by_id`, `get_customer_by_email`, and similar functions each hand-write the same column list. **Risk:** a schema change to `customers` (e.g., adding a column that should be part of the standard select set) requires updating multiple call sites by hand, with a real chance of missing one. **Cleanup:** a shared column-list constant or a thin per-aggregate repository helper, once this duplication is measured as an actual maintenance cost — not before. **Priority: P2.**

### `estimated_twilio_cost_usd` column name is a legacy artifact
`call_logs.estimated_twilio_cost_usd` predates the Plivo migration and is a naming artifact from when Twilio was the telephony provider; the actually-used, live-reconciled field is `estimated_telephony_cost_usd`. **Risk:** low — but a new engineer reading the schema cold could reasonably wonder which field is authoritative. **Cleanup:** document (as done here) or, in a dedicated migration, rename/deprecate the legacy column explicitly. **Priority: P2.**

### JSON-as-longtext instead of native `JSON` type
`realtime_usage.usage_data` and `call_events.event_data` are `longtext` rather than MySQL's native `JSON` type (unlike `audit_logs.metadata_json`, which does use `JSON`). **Risk:** none functionally; forecloses MySQL-side JSON path querying for these columns specifically. **Cleanup:** standardize on native `JSON` for new JSON-blob columns going forward; migrating existing columns is optional and low-priority. **Priority: P2.**

### ~~`knowledge_documents` has no `organization_id`~~ — resolved, table is gone
Superseded by the per-organization `knowledge_chunks` table (`organization_id`, `lang`, `collection`, unique on `(organization_id, doc_id, chunk_index)`), which backs `memory_kb.py`'s per-org BM25 corpus used live in the call path. `knowledge_documents` no longer has any references in `app/` — verified by direct grep on 2026-08-27. Left here as a dated pointer in case an old migration or backup still mentions the retired table name.

## Future Debt (Watch Items — Not Yet Real Problems)

- **`call_logs` table width:** over 60 columns, serving both hot-path per-call writes and cold analytics reads. Not a problem at current volume; worth revisiting (a possible read/write split) only if analytics queries measurably slow down as call volume grows.
- **No repository/abstraction layer over Google Sheets or CDR billing reconciliation:** appropriate today with exactly one concrete implementation of each; would become debt only if a second sheet-like data source or a second billing-reconciliation provider is actually introduced without first extracting an interface, mirroring the telephony abstraction's pattern.
- **No automated conversation-quality evaluation:** current quality assurance is manual live-call review plus cost/latency telemetry. As conversation volume grows, the absence of automated evaluation will increasingly mean quality regressions are found by customers or campaign owners before they're found internally.

## Legacy Code

The Twilio-era pipeline (`twilio_service.py`, `conversation_relay.py`) and most of the LiveKit agent (`app/livekit_agent/`) represent prior architectural iterations retained in the repository. Neither should be extended or relied upon for new work without first confirming — via the same kind of direct production-path trace performed in `IMPLEMENTATION_REPORT.md` — that it is genuinely still inactive. **`app/livekit_agent/memory_kb.py` is the one confirmed exception** (see above) — it is live production code for knowledge retrieval despite its folder. Treat any request to "add a feature to the voice call flow" as targeting `app/api/openai_realtime.py` and the Plivo integration unless a specific reason is given to believe otherwise.

## Risk Summary (Ranked)

1. Signup abuse controls (P1 before public signup exposure) — no email verification/CAPTCHA on open registration; per-tenant credentials, knowledge isolation, RBAC, rate limiting, and billing entitlements are all done (see above).
2. Bulk-campaign credential provisioning (P0 before real-volume use) — blocks proving campaign automation at realistic scale.
3. Frontend dependency advisories (P1) — require tested Vite and React Router major upgrades before broader exposure.
4. Ephemeral dev ingress (P0 for any non-local use, intentionally deferred while work remains local) — blocks staging/production only.
5. Remaining P2 items — real and worth tracking, but not blocking the immediate local hardening sequence.
