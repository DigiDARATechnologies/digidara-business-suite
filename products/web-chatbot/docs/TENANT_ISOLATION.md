# Web Chatbot — Tenant Isolation

Scope: this document covers Web Chatbot only (`products/web-chatbot`). It
does not describe, and does not claim to fix, tenant behavior in CRM,
Voice AI, People, or any other Business Suite product.

## 1. Tenant identity flow

Every Web Chatbot table that holds business-owned data carries a
`tenant_id` foreign key to `tenants.id`: `Agent`, `Conversation`, `Message`,
`Lead`, `CrmOutboxEvent`, `CrmCredential`, `KnowledgeChunk`,
`WhatsAppConnection`, `MessengerConnection`, `InstagramConnection`.

`tenant_id` is **always resolved server-side**, never trusted from client
input:

- **Dashboard requests** (logged-in user): `auth.py::current_user` decodes
  the JWT to get `user_id`, loads that `User` row from the database, and
  returns `AuthenticatedUser.tenant_id` from that row — never from a claim
  inside the token itself, and never from a request body/header.
- **Public widget requests** (no login — the embedded chat/lead-capture
  widget on a customer's website): resolved from `widget_key`, a public,
  per-tenant token safe to embed in client-side JS. `POST /api/leads/capture`
  and `POST /api/chat` both look up `Tenant.widget_key == <supplied key>`
  and use that tenant's `id` for everything downstream.
- **Inbound channel webhooks** (WhatsApp/Messenger/Instagram): resolved from
  the provider's own globally-unique identifier (`phone_number_id`,
  `page_id`, `ig_account_id`), which is a `UNIQUE` column on the
  corresponding `*Connection` table. Documented in each router's own
  comments (e.g. `routers/whatsapp.py::_handle_inbound_message`: *"This
  lookup is the entire tenant-isolation boundary"*).
- **CRM-initiated manual sync** (`POST /api/leads/sync-crm` with
  `X-Sync-Api-Key`): the shared service key only proves the *caller* is
  CRM — it says nothing about *which* tenant to sync. The caller must
  supply `tenant_id` explicitly, and it is validated against real tenants
  (`db.get(Tenant, tenant_id)`) before it can select or alter any data. A
  nonexistent `tenant_id` is rejected with 404, not silently scoped to
  zero rows.

No endpoint accepts a client-supplied `tenant_id` for a normal
authenticated or widget request. The one place a `tenant_id` *is* accepted
as direct input (the service-key sync path above) exists because there is
no user session to infer it from, and it is validated against the
database before use.

## 2. Credential ownership

`crm_credentials_service.py` (new) stores per-tenant CRM delivery
credentials — endpoint, API key, signing secret — encrypted at rest, one
row per tenant (`CrmCredential`, unique on `tenant_id`).

- **Encryption**: reuses this project's existing
  `crypto_utils.encrypt_token`/`decrypt_token` (Fernet, keyed by
  `WHATSAPP_TOKEN_ENCRYPTION_KEY`) — the same utility and key
  WhatsApp/Messenger/Instagram connections already use for equivalent
  secrets-at-rest. This is a deliberate choice to follow the existing
  in-project convention rather than introduce a second encryption key
  (Voice AI's own `tenant_credentials_service.py` uses a separate
  `DATA_ENCRYPTION_KEY` for the same purpose — conceptually the same
  pattern, different key management).
- **Fallback**: `resolve_crm_credentials(db, tenant_id)` returns a
  tenant's own stored credentials if configured, otherwise falls back to
  the shared `CRM_INTEGRATION_URL` / `CRM_INTEGRATION_API_KEY` /
  `CRM_INTEGRATION_SIGNING_SECRET` environment variables — the same three
  env vars every tenant used before this feature existed. A tenant with no
  stored credential keeps working exactly as it did before.
- **API**: `GET` / `PUT` / `DELETE /api/crm-credentials`, authenticated via
  the normal `current_user` dependency (same tenant-scoping mechanism as
  every other dashboard endpoint — this codebase has no separate
  role/admin tier to gate on, so no new one was introduced here).
  `GET` returns only `{configured, last_four, rotated_at}` — never the
  endpoint, API key, or signing secret in plaintext. `PUT` is a partial
  update: an omitted/blank field keeps whatever was previously stored.
- **SSRF protection**: `validate_safe_https_endpoint` (ported from Voice
  AI's `tenant_credentials_service.validate_safe_https_endpoint`) rejects
  any endpoint that is not `https://` or that resolves (via a real DNS
  lookup) to a loopback, private, link-local, reserved, multicast, or
  unspecified address. Checked twice: once when a tenant saves their
  endpoint (`PUT /api/crm-credentials`, immediate feedback), and again by
  `crm_outbox_service.deliver_pending` immediately before every actual
  outbound request — because a hostname's DNS record can change between
  save time and delivery time (DNS rebinding); write-time validation alone
  is not sufficient.

## 3. CRM's current single-tenant receiver limitation

**This is a real, unresolved gap, and Web Chatbot cannot close it from
this branch.** Per `DIGIDARA_COMMON_ARCHITECTURE_V1.md` §1 and the
explicit instruction for this work: CRM is currently single-tenant and
ignores the `tenant_id` field in the payload it receives.

Concretely: every CRM outbox event Web Chatbot sends still includes
`tenant_id` in the signed payload (unchanged — see §4 below), and Web
Chatbot's own delivery path is now fully tenant-aware end to end. But
**CRM's receiving endpoint does not itself use that field to isolate
data** — it was built assuming a single tenant per CRM deployment.

What this means in practice:

- If two Web Chatbot tenants are configured to deliver to the *same* CRM
  deployment (i.e. neither has its own tenant-specific `CrmCredential`, so
  both fall back to the same shared `CRM_INTEGRATION_*` env vars), their
  leads will land in that one CRM deployment without CRM-side tenant
  separation. This was already true before this change (CRM has never had
  per-tenant leads), and this change does not make it worse.
- The tenant-specific CRM credential feature added here *does* let
  different Web Chatbot tenants point at genuinely different CRM
  endpoints (see the "two tenants with their own CRM credentials" test in
  `tests/test_crm_outbox_service.py`) — which is the correct way to get
  real tenant separation today: give each tenant that needs isolation
  its own CRM deployment/endpoint via `PUT /api/crm-credentials`, rather
  than waiting on a CRM-side fix.
- Sending `tenant_id` in the payload does **not**, by itself, make the
  overall pipeline tenant-safe if the receiving CRM deployment is shared
  and unaware of it. Do not represent this integration as "CRM-side
  tenant-safe" to anyone until CRM's own receiver is updated — that is
  explicitly out of scope here (see the "Do not modify CRM" instruction
  this work was scoped under).

## 4. CRM payload contract (unchanged)

The wire contract with CRM's `POST /api/integrations/leads` is untouched
by this work:

```
X-CRM-API-Key:     <api_key>
X-CRM-Timestamp:   <unix seconds>
X-CRM-Signature:   hex HMAC-SHA256(signing_secret, "{timestamp}.{raw_body}")
Idempotency-Key:   <event_key>
```

- `source_system`: `"chatbot"`
- `external_id`: `"chatbot:lead:<lead-id>"`
- `event_id`/event key: `"chatbot.lead.captured:<lead-id>"`
- `tenant_id` remains a field in the payload (unchanged)

What changed is **which** `api_key`/`signing_secret`/`endpoint` a given
event is signed and sent with — resolved per-event from that event's own
`tenant_id` via `resolve_crm_credentials`, instead of one process-wide set
of env vars for every tenant.

## 5. Setup for a multi-tenant deployment

1. Existing deployments need no changes — every tenant keeps using the
   shared `CRM_INTEGRATION_URL`/`CRM_INTEGRATION_API_KEY`/
   `CRM_INTEGRATION_SIGNING_SECRET` env vars until they opt in.
2. Run the new migration: `alembic upgrade head` (adds `crm_credentials`;
   additive only, no existing table is altered).
3. For a tenant that needs its own CRM destination, have an authenticated
   user of that tenant call:
   `PUT /api/crm-credentials {"endpoint": "https://...", "api_key": "...", "signing_secret": "..."}`
4. Confirm with `GET /api/crm-credentials` (masked status only).
5. To revert a tenant to the shared fallback, `DELETE /api/crm-credentials`.

## 6. Test evidence

All tests below live under `products/web-chatbot/backend/tests/` and pass
locally (`python -m pytest -q` — 57 passed at the time of this change,
including the pre-existing suite):

| File | Covers |
|---|---|
| `test_crm_credentials_service.py` | SSRF validator (https-only, DNS resolution, private/loopback/link-local/reserved/multicast/unspecified rejection, multi-homed-hostname rejection); encrypt/store/resolve/status/delete; tenant A's credential never returned for tenant B; env fallback when unconfigured; ciphertext is never plaintext in the DB row or in status responses |
| `test_crm_credentials_router.py` | The authenticated API surface: masked GET, partial-update PUT, unsafe-endpoint rejection, tenant B cannot see tenant A's configured status, DELETE only removes the caller's own tenant's credential |
| `test_crm_outbox_service.py` | Existing CRM outbox tests (idempotency, HMAC contract, non-https rejection, retry/backoff) plus new: `enqueue_lead` rejects a lead/tenant mismatch before writing anything; two tenants with their own stored CRM credentials are delivered to their own endpoint, never each other's; `CrossTenantCapturePathTests` — a widget key cannot capture a lead using another tenant's `agent_id` (404, nothing written), and the same `visitor_id` captured against two tenants produces two separate, non-merged leads |
| `test_sync_crm_service_key.py` | Existing user-session/service-key auth tests plus new: a service-key sync with a nonexistent `tenant_id` is rejected (404) before `deliver_pending` is ever called; a real `tenant_id` is accepted |
| `test_whatsapp_tenant_isolation.py`, `test_messenger_tenant_isolation.py`, `test_instagram_tenant_isolation.py` | Pre-existing/prior-session coverage for the three inbound-channel webhooks — unchanged by this work |

## 7. Unresolved cross-product dependencies

- **CRM's receiver is single-tenant** (§3 above) — the single largest
  remaining gap in the end-to-end pipeline, and it is CRM's to fix, not
  Web Chatbot's. This document does not claim it is fixed, and no change
  in this branch modifies CRM to bypass or conceal that limitation.
- **No canonical tenant/organization model exists yet across the Business
  Suite** (`DIGIDARA_COMMON_ARCHITECTURE_V1.md` §5, §16). Web Chatbot's
  `Tenant` model is independent of People's `tenants`/`tenant_memberships`
  and Voice AI's `organizations` — same word as People, simpler
  single-tenant-per-user shape like Voice AI, plus its own `plan`/
  `widget_key` fields. This was true before this change and is not
  addressed by it; it is a separate, already-flagged architecture
  decision, not a tenant-isolation *bug*.
- **No automated CI has run against this specific change yet** at the time
  of writing — the results above are from a local `pytest -q` run only.
  Confirm the `web-chatbot-ci.yml` GitHub Actions run on this commit
  before treating it as verified in the pipeline's own environment.
