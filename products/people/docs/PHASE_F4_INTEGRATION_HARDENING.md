# Phase F4 — Integration hardening

## Objective and starting baseline

Phase F4 adds durable webhook replay and outbound delivery state while preserving the fail-closed provider boundary. Work started on `product/people` at `215389fc6d84b651bd59aa6e66e937fae9b32f90` with a clean tree and a 427-test backend baseline.

The existing WhatsApp POST webhook accepted every body without authentication and discarded it. The GET verification endpoint used one global environment token, which could not identify a tenant-owned integration. WhatsApp sender methods and scheduled attendance delivery were already blocked. F1 protected scheduled jobs, F2 owned integration metadata/destinations, and F3 owned external identity mappings.

## Architecture and migration

`009_phase_f4_delivery_security` adds three tables:

- `integration_webhook_events` stores a tenant/integration/provider-scoped event ID, safe event type, verified flag, processing status and safe failure code. Raw bodies, signatures and secrets are never stored.
- `integration_deliveries` stores the tenant-owned destination, purpose, SHA-256 idempotency key, optional provider message ID, status, attempt count, retry time and safe error code.
- `integration_delivery_attempts` stores numbered attempts with timestamps, status and safe error code.

Composite foreign keys bind events to their tenant integration, deliveries to both their tenant integration and destination, and attempts to their tenant delivery. Unique constraints enforce replay and delivery idempotency in the database. The migration adds a destination scope index required by the composite delivery foreign key. Existing F1/F2/F3 rows are not changed.

## Webhook verification and replay

No provider documentation or tenant-owned WhatsApp signing-secret reference exists in the repository. Phase F4 therefore does not invent an HMAC format or trust the global verification token. GET verification and well-formed POST callbacks return `WEBHOOK_VERIFICATION_UNAVAILABLE` with 503. POST additionally requires exact `application/json`, rejects malformed JSON and limits bodies to 64 KiB before verification.

Raw bytes exist only in request memory. They are not persisted, echoed or logged. No tenant ID is read from callback query/body. The verification adapter is an explicit fail-closed contract. Once a documented provider algorithm and tenant credential source exist, verified code can server-resolve the integration and call `claim_webhook`; its unique key makes repeats harmless and concurrency-safe before any business effect.

## Delivery idempotency and status

The delivery key is SHA-256 over version, tenant ID, integration ID, destination ID, purpose and stable business key. It contains no secrets. A database claim uses that key and returns the existing delivery for repeats. Claims require an enabled tenant-owned WhatsApp integration and an enabled, verified destination belonging to the same tenant/integration.

Statuses are `PENDING`, `SENDING`, `SENT`, `DELIVERED`, `FAILED`, `RETRY_SCHEDULED`, and `CANCELLED`. The service enforces explicit transitions. Provider acceptance maps to `SENT`, never `DELIVERED`. Verified receipts may move `SENT` to `DELIVERED` or `FAILED`; duplicate, terminal, unknown and foreign-tenant receipts are harmless. Provider message IDs are always queried with tenant and integration scope.

Retries are capped at three attempts with deterministic delays of 60, 120 and 240 seconds. Validation, ownership and permanent failures do not become retryable. `due_deliveries` selects a bounded tenant-scoped batch with row locking and skips records not yet due. It performs no provider polling or sending. No second scheduler or ledger is introduced; a future transport can invoke reconciliation from F1 once provider authentication is available.

## WhatsApp activation decision

**External WhatsApp sending remains FAIL-CLOSED.** F2 has no safe tenant-owned WhatsApp credential reference, no administrative destination-verification workflow exists, and no documented webhook signature contract is present. Existing destinations are never automatically marked verified. The new internal delivery primitives do not call a network transport. `WhatsAppService`, attendance report sending, leave alerts, and scheduler behavior remain blocked.

The only new admin API is `GET /api/integrations/{integration_id}/deliveries`, protected by `integrations.manage`. Tenant context comes from authentication. It returns at most 100 safe delivery records and excludes tenant IDs, idempotency keys, destinations values, payloads and credentials. It exposes no arbitrary status mutation or retry endpoint because execution cannot safely activate.

## Tenant isolation and preserved rules

Every lookup and mutation includes tenant and integration scope. Foreign integration IDs return 404, foreign or disabled/unverified destinations fail before a delivery claim, and provider message IDs cannot update another tenant. Equal event IDs or business keys remain independently scoped by tenant/integration.

F3's critical rule remains unchanged: provider IDs never become employee primary keys, employees are never auto-created or name-matched, and no mappings are inferred. Phase A–F3 authorization, sessions, transaction boundaries, outbound containment, F1 job claims, F2 ownership and F3 mappings remain in place.

## Validation

| Check | Result |
| --- | --- |
| Focused F4 suite | 43 passed in 40.12 seconds; rerun without deprecation warnings as part of the 106-test F3/F4 run |
| F3 + F4 | 106 passed in 82.82 seconds |
| Phase A | 64 passed |
| Phase B | 27 passed |
| Phase C | 42 passed |
| Phase D | 31 passed |
| Phase E | 56 passed |
| Phase F1 | 40 passed |
| Phase F2 | 47 passed |
| Phase F3 | 63 passed |
| Phase F4 | 43 passed |
| Tenancy | 23 passed |
| Combined Phase A–F4 and tenancy | 436 tests passed in 334.50 seconds; the post-test count-print wrapper had a variable-name error after pytest completed |
| Full backend | 470 passed in 335.74 seconds |
| Python compile | 93 files passed |
| Flask import and health | Passed; `/api/health` returned 200 |
| Compose | `docker compose config --quiet` passed with synthetic settings |
| Docker build | Blocked because `python:3.12-slim` was not cached; no pull or retry attempted |
| Fresh migration | Passed through 009 under the existing fresh-schema regression |
| F3 upgrade, rerun and history | Passed under non-root schema ownership; F3 mapping history preserved |
| Replay/idempotency uniqueness | Passed through service and database uniqueness tests |
| Two-tenant/foreign scope | Passed; foreign integrations, destinations, receipts and reconciliation do not cross tenant scope |
| Client | Not run because no frontend changed; previous baseline remains 25 |

All tests use synthetic inputs and disposable MySQL. The global external-I/O fixture prevents live WhatsApp, HikCentral, SMTP, Groq and webhook contact.

## Known limitations and deferrals

Webhook processing and receipt business effects cannot activate until a documented provider signature/timestamp/event contract and tenant-owned signing credential source exist. Destination verification also requires an approved administrative or provider-backed policy. No provider transport, provider polling or stale ambiguous `SENDING` resend is attempted because sending twice would be unsafe without a provider contract.

Phase G remains deferred: payroll/payment canonicalization, payroll invariants/history, fractional leave, geofence policy, unrelated attendance/resignation races, overnight checkout and report semantic work. Phase H remains deferred: distributed rate limiting, trusted proxies, deployment DB readiness, broader migration startup enforcement, unrelated Docker assets, observability redesign, general documentation cleanup, MySQL driver consolidation and GitHub Actions runtime updates.

No commit, push, merge or deployment is performed.
