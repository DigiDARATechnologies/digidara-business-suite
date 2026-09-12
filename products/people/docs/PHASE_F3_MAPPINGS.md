# Phase F3 — External-ID mapping and tenant integration execution

## Starting state

- Branch: product/people.
- HEAD: 3ff8095dac4ec8c99015dfb8c253d47cf7f9d6d1 (F2).
- Initial git status: clean. The expected Phase A–F2 stabilization commits were present.
- Scope: products/people only. No frontend, production access, provider calls, commit, push, merge, or deployment.

## Identity inventory before F3

| Provider/path | External identifier and local lookup | Ownership, collision, unknown and duplicate behavior before F3 |
| --- | --- | --- |
| HikCentral PostgreSQL access_records, services/sync_service.py | employee_id accepted only as a Python integer, looked up as employees.id; person_name/department copied for new employees | F2 bound one enabled integration to the approved environment source. A global employee-PK lookup rejected foreign collisions, but unknown IDs created employees with that PK and provider name. Attendance used tenant/employee/date and first/last punches. |
| Manual /api/sync/hikcentral | Called HikCentralSync directly after owner check | Same implicit identity path. |
| scheduler.hikcentral_job | Called HikCentralSync inside the F1 transaction | Same identity path; F1 protected logical occurrences and retries. |
| Attendance routes/reports | Authenticated local employee references, tenant predicates | No additional provider identity resolver or attendance-import identity path found. |
| WhatsApp Cloud / AiSensy | Destination phone numbers, no employee identity import | All senders remain blocked by Phase D; F2 metadata and verified destination lookup are tenant-owned. |
| SMTP | Account activation/reset address or platform contact inbox | Platform account-security/contact delivery, not a tenant notification importer; unchanged. |
| Groq | Public assistant context only | Phase D private-data containment remains unchanged; no external employee mapping. |

Searches covered external_id, person identifiers/codes, access_records, HikCentralSync, employee references, credentials, and attendance routes. No deterministic legacy mapping table was found. Numeric equality between provider and local IDs is not ownership evidence. There was no separate name-search fallback, but auto-provisioning used provider names; this path is removed entirely.

## Migration 008_phase_f3_mappings

Adds tenant_integration_mappings with id, tenant_id, integration_id, entity_type, external_id, local_entity_id, provider_metadata_json, enabled, created_by, updated_by, created_at and updated_at. Employee is the only entity type. Metadata is reserved nullable and constrained to NULL; the API cannot submit or return provider payloads.

The migration adds a unique employees(tenant_id,id) index, then composite foreign keys from mapping (tenant_id,integration_id) to tenant_integrations and (tenant_id,local_entity_id) to employees. Existing primary keys already guarantee employee pair uniqueness; no data rewrite is needed. Disabled mappings retain their unique external identity. Uniqueness is (tenant_id,integration_id,entity_type,external_id). Different integrations can map the same external ID independently. Multiple explicitly verified external identities may point to one employee.

No mappings are inferred or backfilled. Attendance, employees, configuration, and job history are untouched. Mapping deletion is not exposed; PATCH enabled=false provides soft disable. FK restrictions prevent silently deleting or moving a referenced employee/integration across tenants.

## Normalization contract

One service function is used by both mapping management and provider ingestion:

- Actual Python integers become exact decimal strings. Booleans and floats are invalid.
- Strings have a maximum submitted length of 128 characters. ASCII spaces at the two ends are stripped.
- The resulting ID must contain 1–128 visible ASCII characters, with no internal spaces, tabs, control characters, or Unicode.
- Case and punctuation are preserved. No Unicode folding, numeric parsing of strings, or name matching occurs.
- 00123 and 123 are distinct; integer 123 matches string 123 only. AbC and abc are distinct under ascii_bin storage.
- Unsupported identity forms fail closed and require an explicit future provider contract; this phase does not guess equivalence.

## Mapping service and API

services/integration_mappings.py centralizes create/update/disable, list and resolve. Every operation validates integration ownership and permits only HikCentral employee mappings. Writes validate the local employee's tenant; resolution joins that employee using the same tenant. Resolution returns exactly one local employee ID or None. Invalid input and foreign integration access return fixed errors. Unique/FK conflicts reject the transaction; there is no upsert that changes a conflicting mapping.

| Method | Endpoint | Behavior |
| --- | --- | --- |
| GET | /api/integrations/{integration_id}/mappings | List own mappings, including disabled mappings |
| POST | /api/integrations/{integration_id}/mappings | Create explicit employee mapping |
| PATCH | /api/integrations/{integration_id}/mappings/{mapping_id} | Update fields or soft-disable with enabled=false |
| POST | /api/sync/hikcentral | Existing manual endpoint; returns processed count plus safe summary |

All endpoints require integrations.manage, using authenticated g.tenant_id and g.user_id. Company admins retain management access; employee/HR roles are denied. Foreign integrations/mappings return 404, foreign employee targets return 400, duplicate identities return 409. Client tenant_id and arbitrary metadata fields are rejected by mapping APIs. The legacy sync endpoint ignores request-body tenant IDs and resolves only the authenticated tenant.

Mapping output is allowlisted to id, integration_id, entity_type, external_id, local_entity_id and enabled. Audits use a fixed action and numeric resource ID only; they do not store external IDs, payloads, names, destinations, config, or secrets. Existing F2 best-effort audit behavior is preserved.

## Execution and attendance behavior

services/integration_execution.py provides execute_integration(conn, tenant_id, integration_id, operation). The caller owns its transaction. Supported HikCentral operation: sync_attendance. The service validates tenant ownership, enabled/READY state, provider, the fixed approved secret reference and config before provider I/O. Active ownership is checked through the F2 resolver. It never selects arbitrary environment variable names or falls back to a global tenant.

HikCentralSync also validates these boundaries, including for compatibility callers that omit integration_id. Such callers resolve the integration from the approved database ownership row. Provider rows are normalized and resolved exclusively through mappings. No employee INSERT, name matching, provider-ID-as-local-ID lookup, or automatic mapping creation remains.

Each record contributes to one safe summary counter:

| Counter | Meaning |
| --- | --- |
| processed | A mapped, valid provider record inserted or changed attendance |
| skipped_unmapped | No enabled mapping in this exact tenant/integration |
| skipped_invalid | Invalid external ID, malformed row or non-datetime timestamp |
| duplicates | A mapped punch did not extend/change the stored first/last punches |
| failed | Zero on successful batches; systemic failures return a fixed error and roll back the batch rather than report committed progress |

Unmapped/invalid records continue the batch without employee or attendance writes. Logs contain fixed rejection categories and aggregate counts only. Provider name/department/direction payloads are not written or logged. Attendance remarks use fixed sync labels.

Existing tenant/employee/date dedupe and wall-clock semantics remain. First punches before 14:00 are check-ins (Late from 10:00); later first punches are check-outs. Earlier check-ins and later check-outs retain existing rules. Replays and intermediate punches do not overwrite a later check-out and are counted as duplicates. Broader attendance race handling and domain-rule redesign remain deferred.

The integration row is locked during execution so configuration/mapping edits wait for the attendance transaction. Mapping resolution locks the association and employee through commit. A systemic database/provider failure rolls back attendance; it is not converted into a skipped record.

## F1 and outbound boundaries

The scheduler still dispatches hikcentral_sync through the unchanged F1 execute claim, tenant-scoped occurrence key, session lock, retry/recovery and attempt ledger. Its handler calls the new tenant execution service on the claim connection. Attendance and job completion commit together. Duplicate occurrences do not contact the provider twice. Nonowners remain skipped. The sync module's command-line entry now delegates to durable scheduler dispatch.

The existing manual admin endpoint remains synchronous and uses the same execution validation/transaction; it does not create a second job ledger. F1 remains the scheduled execution authority.

WhatsApp execution is rejected even with enabled, verified tenant destinations. No recipient selection, global fallback, credential resolution, or network send occurs. Existing senders, webhooks and F2 destination ownership logic remain unchanged. SMTP/platform account mail and public AI require no new execution adapter.

## Operator steps (not performed on production)

1. Apply the migration chain with the existing migration runner before web/scheduler startup.
2. As a tenant administrator, list /api/integrations and identify the own HikCentral integration. F2 supports only the single owner of legacy_hikcentral_env; another tenant's unbound integration cannot execute.
3. Obtain authoritative provider identity-to-employee evidence outside this application. Existing PK equality or names alone are insufficient.
4. POST to the integration's mappings endpoint, for example: {"entity_type":"employee","external_id":"00123","local_entity_id":101,"enabled":true}. The local ID must be that tenant's verified employee.
5. Review mappings with GET. Correct an explicit mapping with PATCH; disable obsolete associations using {"enabled":false}.
6. Use the existing authorized manual sync or the F1 scheduler. Review skipped_unmapped/skipped_invalid counts and resolve unknown identities explicitly. Empty mappings safely skip all provider records.

No tenant configuration, employee or mapping records were added to a production database during this work.

## Validation results

All database tests used disposable MySQL 8.4 with synthetic data. Provider calls were mocked and the shared external-I/O guard remained enabled.

| Check | Result |
| --- | --- |
| Mapping model/normalization stage | 27 passed |
| Mapping API/RBAC stage | 15 passed |
| Execution/migration first stage | 19 passed, 2 rerun failures; fixed the index metadata query to consume a single result |
| Complete F3 plus C/F1/F2 compatibility | 192 passed in 204.61 seconds, including both corrected rerun tests |
| Final Phase A | 64 passed |
| Final Phase B | 27 passed |
| Final Phase C | 42 passed |
| Final Phase D | 31 passed |
| Final Phase E | 56 passed |
| Final Phase F1 | 40 passed |
| Final Phase F2 | 47 passed |
| Final Phase F3 | 63 passed |
| Final tenancy | 23 passed |
| Final combined phase regression (one run) | 393 passed in 324.77 seconds |
| Full backend (one run) | 427 passed in 255.00 seconds |
| Client tests/build | Not run: no frontend changes; prior reported baseline 25, not reverified here |
| Python compile | Passed, 90 backend Python files |
| Flask import/health | Passed; /api/health returned 200 in an offline container |
| Compose config --quiet | Passed with synthetic environment values |
| Docker build | BLOCKED: required python:3.12-slim base image is not cached. No pull or repeated build attempts |
| Fresh schema / F2 upgrade | Passed under non-root schema owner; health returned 200 |
| Migration rerun | Passed through runner and direct 008 rerun; migration timestamps unchanged |
| Existing history | F2 attendance rows unchanged across upgrade |
| Two-tenant identical external ID | Independent mappings resolve only their own employee; composite FK rejects cross-tenant inserts |
| Unmapped-write prevention | Passed; no attendance, employees, or mappings created |
| Diff checks | Passed; new files also checked for trailing whitespace |
| Disposable resource cleanup | Passed; all `people-f3-*` containers removed |

The phase regression and full backend suite were each invoked once. Docker validation did not contact production or live providers.

## Changed files

New:
- backend/migrations/versions/008_phase_f3_mappings.py
- backend/services/integration_mappings.py
- backend/services/integration_execution.py
- backend/tests/security/test_phase_f3_mappings.py
- docs/PHASE_F3_MAPPINGS.md

Modified:
- backend/routes/integrations.py
- backend/routes/sync.py
- backend/scheduler.py
- backend/services/sync_service.py
- backend/tests/security/test_phase_c.py
- backend/tests/security/test_phase_f1_jobs.py
- backend/tests/security/test_phase_f2_integrations.py
- backend/tests/test_scheduler.py

Existing C/F1 tests now seed explicit synthetic mappings where a mapped sync is intended. The C unknown-ID test now requires no auto-created employee. Scheduler mocks follow the execution routing; the F2 migration assertion allows later migrations while still requiring F2. No security assertions were removed.

## Limitations and deferred work

Only the F2 single environment-backed HikCentral source can execute. Independent tenant mappings are supported and tested, but additional tenants need a future approved credential source before provider execution. IDs use the documented strict ASCII contract; no Unicode/provider-specific equivalence is assumed. The existing provider query still reads records since 2025-01-01; cursor/pagination redesign is outside F3. No frontend was changed. The schema reserves no usable arbitrary provider metadata. Full production readiness is not claimed.

F4 remains unimplemented: webhook signatures, replay protection, timestamp tolerance, delivery idempotency keys, durable outbound delivery ledger, receipts, retry reconciliation, final WhatsApp activation and webhook endpoint hardening. Payroll, leave integrity, geofencing, broader attendance races, AI reporting semantics, distributed rate limits, deployment hardening and sibling products are also deferred.

All changes remain uncommitted. No push, merge or deployment was performed. No live provider or production service was contacted. Disposable test resources are removed after validation.
