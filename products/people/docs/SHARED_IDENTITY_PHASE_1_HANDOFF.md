# Shared Identity Phase 1: Voice and CRM Owner Handoff

## Current status

People Shared Identity Phase 1 is complete on `product/people` at `0c7a97dba3eb3deb20815619d3e0881eb7ffda76`; hosted People CI is green. The committed reference implementation is `backend/shared_identity.py` and the language-neutral fixture is `contracts/shared_identity_v1.json`.

Voice and CRM were re-inspected as read-only Git objects. Voice is at `3e8aff9c2f963a72e303612a6911ddfc67e86432` (`origin/product/voice-ai`) and has advanced since the original analysis. CRM remains at `ec4b31567c878397362799c5cd33b1ae4eb5bfc1` (`origin/product/crm`). No Voice or CRM files, tests, configuration, migrations, branches, or worktrees were changed.

## Canonical contract

The canonical tenant identifier is People `tenants.id`: a positive signed 64-bit integer stored in the authoritative system and serialized across service boundaries as a base-10 string with no sign, spaces, or leading zeroes. Product-local auto-increment IDs are not canonical merely because their numeric values happen to match. Tenant and workspace are the same Phase 1 authorization boundary; the Voice workspace slug is only a locator.

People `users` is the human authentication authority and an active `tenant_memberships` row is the People authorization authority. Existing product-local user sessions and RBAC remain unchanged in this handoff. Client or event fields never create tenant authority.

The service token uses this exact contract:

| Element | Required value or rule |
|---|---|
| JOSE algorithm | `HS256`, pinned during verification |
| JOSE key ID | `kid` selects one injected credential record; it is not a secret |
| `iss` | `digidara-business-suite` |
| `sub` | Producer service ID; Voice uses `voice` |
| `aud` | Exact scalar destination; CRM uses `crm` |
| `tid` | Canonical tenant decimal string |
| `scope` | Nonempty string array; this flow requires `crm.leads.write` |
| `iat`, `exp` | Integer timestamps validated by the consumer |
| `jti` | Nonempty unique token ID |
| `ver` | Integer `1` |
| Lifetime | 60 seconds by default; no more than 300 seconds |

Credential lookup resolves `kid` to an injected record containing `service_id`, a secret of at least 32 characters, `enabled`, allowed canonical tenant IDs, audiences, and scopes. Issuance cannot exceed that authority. Verification checks signature, issuer, expiry, exact audience, version, maximum lifetime, service identity, credential tenant allow-list, credential audience allow-list, granted-scope subset, and the required action scope. Unknown, removed, malformed, short-secret, or disabled credentials fail closed.

Safe logs may include service ID, canonical tenant ID, audience, sorted scopes, token ID, outcome category, and request/correlation ID. They must never include the JWT, signing secret, `Authorization` header, API key, password, or refresh token.

## Current Voice implementation and owner tasks

Voice uses numeric `tenants.id`; its UI calls the tenant slug a workspace ID. Authentication uses a product-local HS256 user JWT and rechecks `app_users.tenant_id` against an active tenant. `tenant_memberships` exists, although the current request authenticator still resolves authority through `app_users.tenant_id`. Existing tenant isolation must remain intact.

Voice now has a real CRM delivery path:

1. `app/services/call_log_service.py` queues completed inbound calls after local finalization.
2. `app/services/crm_outbox_service.py` writes `crm_outbox_events` and retries delivery.
3. `app/main.py` runs the background retry worker.
4. `app/services/tenant_credentials_service.py` resolves per-tenant CRM endpoint/signing-secret settings, with legacy environment fallback.
5. `app/database/db.py` defines the outbox schema.
6. `.env.example` describes the optional legacy CRM gateway settings.
7. `tests/test_crm_outbox_service.py` covers only stable enqueue identity and missing configuration.

The current sender signs the raw body with a per-tenant HMAC and sends `X-DigiDARA-Signature` plus `Idempotency-Key`. It does not send a People service JWT, timestamp, `kid`, audience, or scope. Its payload includes Voice's local numeric `tenant_id`, local customer ID, call summary, qualification, score, outcome, and follow-up data. It does not include the CRM ingestion route's required phone number. The configured endpoint may therefore be a gateway, but it is not directly compatible with CRM's current `/api/integrations/leads` contract.

The Voice owner must:

1. Add an explicit nullable `canonical_tenant_id` to the Voice tenant boundary, unique when present and large enough for People signed `BIGINT`. Provision it through an authenticated administrative process; never derive it from the Voice row ID, slug, name, email, or position. CRM delivery remains disabled for a tenant until it is mapped.
2. Change `crm_outbox_events` to snapshot the canonical tenant ID as a decimal string when an event is created. Existing queued rows must not be guessed or silently backfilled; either map them from an approved tenant mapping or leave them quarantined for manual review.
3. Extend the tenant-owned CRM credential record from `endpoint` and legacy `signing_secret` to include a non-secret `kid` and the Phase 1 service signing secret. Reuse encrypted `api_credentials` storage or the deployment secret manager. Do not return the secret from the integrations API or display it through status responses.
4. Add a small service-token module matching the committed People fixture. It must issue `sub=voice`, `aud=crm`, the mapped canonical `tid`, `scope=[crm.leads.write]`, unique `jti`, and a lifetime no longer than 300 seconds.
5. Update `crm_outbox_service.py` to mint a new short-lived token for every delivery attempt and send `Authorization: Bearer <token>`. Never persist the JWT in the outbox.
6. Carry the canonical tenant string in the event envelope and ensure it matches the token. Retain the stable `event_id`/`Idempotency-Key` across retries.
7. Define the lead projection CRM can consume. At minimum include a stable external ID, name, phone, source system, and service/category information, resolving them from the tenant-scoped Voice customer/call data before enqueue. Do not make CRM interpret an unscoped Voice `customer_id`.
8. Preserve and propagate the current `X-Request-ID`, generating one where absent. Do not put tokens or secrets in `last_error` or exception text.
9. Keep events pending or move them to an explicit configuration-error state when canonical mapping, endpoint, credential, or allowed scope is unavailable. Fail closed; do not fall back to Voice tenant `1` or a shared signing secret.

Likely Voice owner files are `app/services/crm_outbox_service.py`, `app/services/tenant_credentials_service.py`, `app/services/call_log_service.py`, `app/database/db.py`, an additive migration, `.env.example`, and focused tests such as `tests/test_crm_outbox_service.py`. `app/main.py` should need a change only if worker error classification or correlation propagation requires it.

Voice tests must cover explicit canonical mapping, unmapped tenant rejection, exact claims, lifetime, missing/invalid/disabled credential configuration, unavailable scope, stable retry idempotency, payload projection, correlation propagation, and absence of secrets/tokens from logs and `last_error`.

## Current CRM implementation and owner tasks

CRM authenticates normal users with Flask-JWT-Extended and enforces product-local active-user roles and page permissions. Those user routes must remain unchanged. The service integration boundary is `backend/routes/integrations.py`, `POST /api/integrations/leads`.

That endpoint currently requires one global `CRM_INTEGRATION_API_KEY` plus `CRM_INTEGRATION_SIGNING_SECRET`, an `X-CRM-Timestamp`, and HMAC-SHA256 over `timestamp + '.' + body`. It has no service, audience, scope, or tenant binding. `CRM_AGENCY_ID` defaults to `2`, but the lead ingestion route does not use it. Lead deduplication is globally unique on `(source_system, external_id)` and fallback lookup is globally scoped by `(phone, source)`. Although a legacy migration refers to `leads.agency_id`, the current `Lead` model and primary schema do not expose that column, and CRM has no agency model/table serving as a foreign-key authority.

The smallest safe mapping is **an explicit canonical-tenant-to-agency mapping table**. Adding a canonical ID to a nonexistent agency record is not possible, and integration JSON is an unsuitable identity authority. The CRM owner should add a table such as `suite_tenant_agency_mappings` with a canonical tenant `BIGINT`, an agency ID, active/disabled status, timestamps, and unique constraints on both IDs. Because CRM currently lacks an agency authority table, the same owner change must define how valid agency IDs are provisioned and validated; arbitrary values must not be accepted at request time.

The owner must also make agency ownership real on tenant-scoped CRM data: expose `agency_id` in the `Lead` model and schema, assign it only from the verified mapping, include it in every integration lookup and insert, and replace global integration uniqueness with `(agency_id, source_system, external_id)`. The fallback phone/source lookup must also include `agency_id`. Existing rows must be migrated from an approved source or quarantined; no default `2` backfill or inferred mapping is acceptable.

The CRM owner must:

1. Add a verifier matching the People reference and fixture, using the request's `kid` to select a secret-manager credential record.
2. Require `iss=digidara-business-suite`, `sub=voice`, exact `aud=crm`, `scope` containing `crm.leads.write`, version `1`, valid timestamps, lifetime at most 300 seconds, an allowed canonical `tid`, and a nonempty `jti`.
3. Resolve signed `tid` through one active mapping to one agency and fail closed when absent, disabled, duplicate, or ambiguous.
4. Compare any event/body tenant value with authenticated `tid`; reject a mismatch. Never use a body/header/query agency or tenant ID as authority.
5. Pass the resolved agency as server-owned context into normalization, deduplication, insert/update, scoring, acknowledgement, activity logging, and response serialization.
6. Consume Voice's stable event ID or `Idempotency-Key` in an agency-scoped idempotency record so network retries return the original result without repeating scoring or acknowledgements.
7. Preserve normal CRM user JWT and permission behavior.
8. Log only safe identifiers and preserve `X-Request-ID`; sanitize authentication exceptions before logging.

Likely CRM owner files are `backend/config.py`, `backend/routes/integrations.py`, a new internal service-auth module, `backend/models/lead.py`, `backend/models/__init__.py`, new mapping/idempotency models, `backend/schema.sql`, an additive migration, and focused integration/schema tests. `backend/app.py` should only register deterministic migration/model changes; it must not add request-time DDL.

CRM tests must cover valid Voice token, invalid signature, expiry, excessive lifetime, unknown or disabled `kid`, wrong issuer/audience/service/version, missing or escalated scope, invalid/noncanonical tenant, missing/disabled/ambiguous agency mapping, Tenant A token with Tenant B body/resource, body spoofing, agency-scoped deduplication, replay/idempotency, normal-user compatibility, correlation propagation, and log redaction.

## Backward-compatible CRM migration

Keep the existing `/api/integrations/leads` API-key/timestamp/HMAC route temporarily for Google Forms, chatbot, WhatsApp, and other legacy callers. Add a distinct internal route such as `POST /api/internal/voice/leads` for the Phase 1 JWT contract. Both routes may call a refactored lead-ingestion service, but the internal route must supply an authenticated, mapped agency context and may never fall through to legacy authentication.

This separate route avoids ambiguous dual-authentication precedence and preserves existing integrations. After all legacy callers gain explicit tenant identity, owners can migrate each caller and later retire the global path through a separately reviewed change. The global API key must never be accepted on the new Voice route.

## Configuration ownership

| Owner | Setting or data | Classification |
|---|---|---|
| People/platform | Contract fixture, issuer, maximum lifetime, claim and canonical-ID rules | Normal versioned configuration |
| Voice tenant provisioning | Voice tenant to canonical People tenant mapping | Persistent controlled metadata |
| Voice runtime | CRM URL, `kid`, signing secret, allowed audience/scope | URL/`kid` normal config; signing secret in encrypted tenant storage or secret manager |
| CRM runtime | Credential registry keyed by `kid`, expected issuer/service/audience/scope | Public identifiers normal config; signing secrets in secret manager |
| CRM provisioning | Canonical tenant to agency mapping and status | Persistent controlled metadata |
| Both | Default token lifetime of 60 seconds and maximum 300 seconds | Normal versioned configuration |

Use separate credential records per Voice tenant where operationally practical. Rotation adds a new `kid`, makes the verifier accept both during a short overlap, switches Voice, drains retries, and removes or disables the old record. No real values belong in source, Compose, tests, examples, or documentation.

## Synthetic flow

Assume a fake People tenant `1001`, a Voice tenant mapped explicitly to `1001`, fake `kid=voice-tenant-1001-v1`, and CRM mapping `1001 -> agency 501`. Voice projects a completed call into a tenant-scoped lead event, then signs claims like:

```json
{
  "iss": "digidara-business-suite",
  "sub": "voice",
  "aud": "crm",
  "tid": "1001",
  "scope": ["crm.leads.write"],
  "iat": 1788900000,
  "exp": 1788900060,
  "jti": "synthetic-token-id",
  "ver": 1
}
```

The JOSE header contains `{"alg":"HS256","kid":"voice-tenant-1001-v1"}`. CRM selects the fake credential by `kid`, verifies all claims, resolves canonical tenant `1001` to agency `501`, confirms the event tenant is `1001`, and performs all lead and idempotency operations with server-derived agency `501`. These identifiers and timestamps are illustrative only; no token or credential is included.

## Required security outcomes

| Flow | Result |
|---|---|
| Valid Voice / Tenant A to mapped CRM Tenant A | Pass |
| Valid Voice / Tenant A to CRM Tenant B | Reject |
| Valid token with wrong audience | Reject |
| Expired or overlong token | Reject |
| Unknown or disabled `kid` | Reject |
| Missing `crm.leads.write` | Reject |
| Tampered signature | Reject |
| Missing or ambiguous tenant-agency mapping | Reject |
| Body tenant differs from authenticated `tid` | Reject |
| Unauthenticated request | Reject |
| Legacy API key on the internal Voice endpoint | Reject |

## Future disposable cross-product E2E

1. Start disposable People, Voice, and CRM databases and services with outbound providers disabled.
2. Create People canonical tenants `1001` and `1002` and active memberships using fixtures.
3. Provision explicit Voice mappings to those canonical IDs.
4. Provision CRM agencies and explicit one-to-one canonical mappings.
5. Inject fake, tenant-bounded Voice credentials and the matching CRM verifier registry through test secret mounts.
6. Create a Tenant A Voice customer and completed inbound call with the CRM-required lead projection.
7. Finalize once and verify one durable Voice outbox event.
8. Deliver the event and capture only safe correlation metadata.
9. Verify CRM resolves Tenant A, creates exactly one agency-owned lead, records idempotency, and returns success.
10. Redeliver the same event and verify no duplicate scoring, acknowledgement, activity side effect, or lead.
11. Repeat with a Tenant A token and Tenant B event/resource and verify rejection with no database mutation.
12. Verify invalid signature, expired token, unknown/disabled key, wrong audience/service, and missing scope all fail without mutation.
13. Verify missing mappings fail closed and remain observable/retryable in Voice.
14. Run the focused Voice and CRM suites, then each owner's normal regression gate before controlled staging activation.

No live People, Voice, CRM, telephony, messaging, AI, email, or customer system is required.

## Known limitations

People publishes a reference implementation rather than a network token service. HS256 requires both producer and consumer to hold the selected secret. Durable `jti` replay state is not in the People reference; CRM must implement idempotency because lead creation and acknowledgements have side effects. CRM currently lacks a complete agency-owned lead model, and historical ownership cannot be inferred. Voice's existing queued event payloads may be insufficient for CRM and cannot be silently assigned canonical tenants.

## Acceptance checklist

PEOPLE:

- [x] canonical tenant contract
- [x] membership authority
- [x] service-auth reference implementation
- [x] contract fixture
- [x] security tests
- [x] hosted CI

VOICE:

- [ ] canonical tenant mapping
- [ ] service credential configuration
- [ ] CRM token generation
- [ ] authenticated CRM caller
- [ ] Voice tests

CRM:

- [ ] canonical tenant/agency mapping
- [ ] service JWT verifier
- [ ] audience enforcement
- [ ] scope enforcement
- [ ] tenant enforcement
- [ ] CRM tests

CROSS-PRODUCT:

- [ ] Tenant A success
- [ ] Tenant A -> Tenant B rejection
- [ ] invalid credential rejection
- [ ] expired credential rejection
- [ ] missing scope rejection
- [ ] staging E2E complete
