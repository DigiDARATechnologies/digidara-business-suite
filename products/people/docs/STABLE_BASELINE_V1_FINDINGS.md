# Stable Baseline V1 final finding matrix

This matrix closes the Phase A–H stabilization audit at revision `5cdaca0`. Original severity, priority, and status reproduce the prior 35-finding matrix. Final status is based on current application code and tests. Historical phase reports remain point-in-time records and do not override this matrix.

`CLOSED FOR BASELINE — EXTERNAL ACTIVATION OUT OF SCOPE` means the application trust boundary is complete and fail-closed; optional live transport still requires a verified provider contract and deployment-owned credentials. `CLOSED — REVIEWED ARCHITECTURAL DECISION` means review found no unresolved correctness or security defect and a forced rewrite would add regression risk without a baseline benefit.

| ID | Severity | Priority | Phase | Finding | Original status | Final status | Evidence | Tests | Notes |
|---|---|---|---|---|---|---|---|---|---|
| K1 | Critical | P0 | A | Authentication trust boundary | CLOSED | CLOSED | Phase A middleware and database-derived identity | Phase A and auth suites | No remaining defect |
| K2 | Critical | P0 | A/C | Tenant ownership enforcement | CLOSED | CLOSED | Membership-derived tenant and tenant-qualified operations | Tenancy suites | Client tenant fields do not authorize |
| K3 | High | P1 | C/E | Private employee-file access | CLOSED | CLOSED | Authenticated private storage and randomized paths | Document security tests | Storage operations are deployment-owned |
| K4 | Critical | P0 | E | Conflicting schema authorities | CLOSED | CLOSED | Ordered immutable migrations `000`–`011` | Migration suites | Ledger is authoritative |
| K5 | Critical | P0 | E | Duplicate identity authorities | CLOSED | CLOSED | `users` authenticates; memberships authorize | Phase E identity/recovery | Compatibility columns are non-authoritative |
| K6 | Critical | P0 | G1 | Payroll/payment authority ambiguity | CLOSED | CLOSED | Payroll calculation authority and linked settlement history | G1 suite | Unlinked legacy payments remain identifiable |
| K7 | High | P1 | D | Unsafe/unreachable chatbot flows | CLOSED | CLOSED | Deterministic tenant/RBAC path and bounded fallback | Phase D tests | Generated SQL disabled |
| K8 | Critical | P0 | F1–F4 | Scheduler and outbound reliability | CONTAINED | CLOSED FOR BASELINE — EXTERNAL ACTIVATION OUT OF SCOPE | Dedicated scheduler, durable job claims/retries and delivery ledger; unsupported transport fails closed | F1/F4 suites | Activation needs a reviewed provider contract |
| K9 | Medium | P2 | H2 | Multiple MySQL clients | ACCEPTED LIMITATION | CLOSED — REVIEWED ARCHITECTURAL DECISION | Connector/Python owns shared DB/migrations/runtime; PyMySQL is isolated to `admin_payroll.py` and `notifications.py` | Full backend, G1, notification/runtime suites | Consolidation has no demonstrated benefit and risks cursor/transaction regressions |
| K10 | High | P1 | H2 | Documentation drift | CLOSED | CLOSED | H2 README, operations, checklist and matrix | H2 tests | Historical reports retain historical wording |
| N1 | Critical | P0 | A | Public/auth route bypass | CLOSED | CLOSED | Exact public allow-list and authenticated API middleware | Phase A tests | No prefix bypass |
| N2 | Critical | P0 | C | Cross-tenant object access | CLOSED | CLOSED | Tenant-qualified reads and writes | C/two-tenant tests | Anti-enumeration retained |
| N3 | High | P1 | A/C | Inconsistent RBAC | CLOSED | CLOSED | Central permissions and decorators | Authorization suites | Existing roles retained |
| N4 | Critical | P0 | B | Refresh-token replay/session lifecycle | CLOSED | CLOSED | Digest-only rotating families and reuse revocation | Phase B suite | Client storage unchanged |
| N5 | Critical | P0 | B/E | Password reset and activation safety | CLOSED | CLOSED | One-time challenges, bounds, expiry and resend | B/E/resend tests | Durable mail queue is future work |
| N6 | High | P1 | C/E | Public or predictable private files | CLOSED | CLOSED | Server paths and authenticated download | Private-file tests | Backup encryption is deployment-owned |
| N7 | High | P1 | C | Tenant mixing in aggregate queries | CLOSED | CLOSED | Tenant-qualified reports and aggregates | C isolation tests | No remaining defect |
| N8 | High | P1 | H1 | Process-local limits and proxy spoofing | CLOSED | CLOSED | External Redis required in production; one trusted proxy hop | H1 tests | Redis HA is deployment-owned |
| N9 | Critical | P0 | G1 | Payroll arithmetic/lifecycle races | CLOSED | CLOSED | Decimal arithmetic, legal transitions, locks and idempotent settlement | G1 suite | No remaining defect |
| N10 | High | P1 | G1 | Leave precision/lifecycle errors | CLOSED | CLOSED | Exact half-days, transitions, overlap and concurrency guards | G1/G2 suites | AM/PM is a future product feature |
| N11 | High | P1 | G2 | Geofence bypass and accuracy expansion | CLOSED | CLOSED | Server policy and accuracy/geofence bounds | G2 tests | Coordinates remain configuration |
| N12 | High | P1 | G2 | Attendance/resignation races | CLOSED | CLOSED | Employee/session locks and one-open-session guard | G2 tests | Complex shifts are future work |
| N13 | Critical | P0 | D/F2–F4 | Global/unsafe outbound integrations | CONTAINED | CLOSED FOR BASELINE — EXTERNAL ACTIVATION OUT OF SCOPE | Tenant-owned metadata, secrets references, destinations, mappings and fail-closed transport | D/F2–F4 suites | Provider activation is external scope |
| N14 | High | P1 | G2 | Non-deterministic report semantics | CLOSED | CLOSED | Active populations, distinct employees and completed durations | G2 tests | Break rules are future policy |
| N15 | Critical | P0 | D | HR data forwarded to AI | CLOSED | CLOSED | Local deterministic handlers and bounded prompt privacy | Phase D tests | External fallback is bounded |
| N16 | High | P1 | H1 | Incomplete Docker/runtime contract | CLOSED | CLOSED | Product-root images, five-service Compose and Nginx | H1/E2E | Registry/release are environment-owned |
| N17 | Critical | P0 | H1 | Liveness/readiness/migration ambiguity | CLOSED | CLOSED | Migration-first startup and schema-aware readiness | H1 tests | DB user needs migration privileges |
| N18 | High | P1 | E/H1 | Untruthful SMTP outcomes | CLOSED | CLOSED | Ten-second timeout, truthful status and resend recovery | Mail/E tests | Durable queue is future enhancement |
| N19 | High | P1 | D/H1 | Sensitive/unstructured logging | CLOSED | CLOSED | Request IDs, safe route/status fields and redacted errors | D/H1 tests | Aggregation/metrics are infrastructure-owned |
| N20 | Critical | P0 | E | Partial transactional recovery | CLOSED | CLOSED | Explicit rollback, cleanup and reconciliation states | Phase E tests | Operators monitor reconciliation |
| PSC-01 | Critical | P0 | E | Non-atomic employee provisioning | CLOSED | CLOSED | Transactional identity/membership and post-commit mail | E tests | Mail cannot roll back business state |
| PSC-02 | High | P1 | H1 | Distributed throttling/proxy trust | CLOSED | CLOSED | Shared Redis enforcement and trusted-peer parsing | H1 tests | Compose Redis is single-node/ephemeral |
| PSC-03 | High | P1 | G2 | Overnight checkout failure | CLOSED | CLOSED | Latest authoritative open session closes across dates | G2 tests | No fabricated timestamps |
| PSC-04 | Critical | P0 | E | Credential/identity recovery inconsistency | CLOSED | CLOSED | Activation/reset lifecycle and session revocation | B/E tests | Legacy compatibility retained |
| PSC-05 | Critical | P0 | F2–F4 | Provider ID/outbound trust boundary | CONTAINED | CLOSED FOR BASELINE — EXTERNAL ACTIVATION OUT OF SCOPE | Explicit mappings, tenant-owned execution, unmapped rejection, tenant-scoped writes and webhook/delivery ledgers | F2–F4 suites | HikCentral/WhatsApp activation remains external; mappings cannot be bypassed |

Final totals: **31 CLOSED**, **1 CLOSED — REVIEWED ARCHITECTURAL DECISION**, **3 CLOSED FOR BASELINE — EXTERNAL ACTIVATION OUT OF SCOPE**, **0 CONTAINED**, **0 ACCEPTED LIMITATION**, **0 OPEN/PARTIAL/DEFERRED**. All **35/35 findings are appropriately resolved for Stable Baseline scope**.
