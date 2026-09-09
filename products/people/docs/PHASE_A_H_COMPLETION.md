# DigiDARA People Phase A–H Completion

## Decision

**APPLICATION STABILIZATION COMPLETE**

All 35 Phase A–H findings are technically closed or formally resolved at the application trust boundary. This does not claim that optional live providers, infrastructure HA, centralized telemetry, or future HR features are implemented.

The audit started on `product/people` at `5cdaca0dc1311d905231cf1843e0e9626d6f2ae3` with a clean tree. Migrations end at `011_phase_g2_attendance_integrity`. Stable Baseline V1, its release checklist and E2E record, Shared Identity Phase 1, and hosted CI configuration were present.

## Stabilization objective and phase results

Phases A–H established authenticated server-derived tenant context, enforceable RBAC, secure sessions/recovery, private data boundaries, deterministic AI access, durable integrations/jobs, authoritative payroll and attendance semantics, and migration-first runtime readiness without replacing the product architecture.

| Phase | Objective | Result | Evidence |
|---|---|---|---|
| A | Security containment | COMPLETE | Authentication boundary, tenant context, RBAC and reset containment |
| B | Authentication/session security | COMPLETE | Rotating digest-only refresh families, replay response, logout and revocation |
| C | Authorization/tenant boundaries | COMPLETE | Tenant-qualified APIs, self-service limits and private files |
| D | Privacy/outbound containment | COMPLETE | Deterministic AI, no generated SQL, bounded prompts and blocked unsafe outbound paths |
| E | Schema/identity/transaction recovery | COMPLETE | Ordered schema, membership authority, atomic provisioning and rollback/recovery |
| F1–F4 | Durable jobs/integrations | COMPLETE | Claims/retries, tenant configuration, mappings, replay and delivery idempotency |
| G1–G2 | Payroll/leave/attendance integrity | COMPLETE | Fixed-point payroll, immutable history, half-days, locks, geofence and reports |
| H1–H2 | Runtime/CI/documentation | COMPLETE | Startup/readiness, Redis/proxy policy, safe logs, Compose/images, CI and docs |

## Security re-audit

- **Authentication:** password policy, bounded reset challenges, one-time activation, rotating refresh families, replay detection, logout and account/membership revocation remain implemented.
- **Authorization:** active `tenant_memberships` supplies authority; RBAC and employee self-service use server-derived tenant context.
- **Data:** private files use server-owned paths and authenticated access; destructive account actions preserve HR history.
- **AI:** structured tenant queries produce deterministic answers; generated SQL is disabled and submitted conversation history is not forwarded externally.
- **Integrations:** configuration, secret references, destinations and mappings are tenant-owned. Unmapped identities are skipped. Jobs, webhook claims and deliveries have durable uniqueness and bounded retries. Unsupported transport fails closed.
- **Runtime:** migrations precede Gunicorn, readiness checks the latest ledger, production requires shared Redis and explicit proxy trust, and logs expose safe request IDs/categories.

Shared Identity Phase 1 strengthens the suite contract without changing Phase A–H status. Unfinished Voice/CRM adoption is outside the People stabilization boundary.

## Final non-closed-item decisions

### K8 — scheduler and outbound reliability

One scheduler owns execution, persistent occurrence/attempt rows support claiming and retry, and the F4 ledger supplies delivery state and idempotency. WhatsApp network transport lacks a verified external signature, credential and destination-verification contract. People sends nothing unsafely and fails closed. **CLOSED FOR BASELINE — EXTERNAL ACTIVATION OUT OF SCOPE**.

### N13 — global/unsafe outbound integrations

F2–F4 replaced implicit global authority with tenant-owned integrations, approved secret references, destinations, mappings, replay records and delivery keys. A future provider adapter requires external specifications and credentials. **CLOSED FOR BASELINE — EXTERNAL ACTIVATION OUT OF SCOPE**.

### PSC-05 — provider ID/outbound trust boundary

HikCentral identities resolve only through explicit tenant/integration mappings; missing mappings are skipped, writes are tenant-qualified and retries are durable. WhatsApp callbacks and delivery cannot activate without verified contracts. The PostgreSQL source shape is an external constraint, not an authorization defect. **CLOSED FOR BASELINE — EXTERNAL ACTIVATION OUT OF SCOPE**.

### K9 — multiple MySQL clients

Connector/Python owns the shared connection factory, migrations, readiness, scheduler, scripts and most routes. PyMySQL is isolated to `admin_payroll.py` and `notifications.py`, whose context-managed dictionary cursor and transaction behavior is established and regression-tested. Consolidation offers no demonstrated security/reliability gain and creates avoidable risk. **CLOSED — REVIEWED ARCHITECTURAL DECISION**.

No finding required application or migration changes.

## Post-baseline evidence and final matrix

The disposable post-baseline E2E passed 639 backend tests with zero skips, 25 client tests, frontend production images, migrations `000`–`011`, health/readiness, scheduler, proxy and browser journeys with outbound providers disabled. Shared Identity later increased collection to 654 and its focused 14 tests passed.

The authoritative row-level matrix is [STABLE_BASELINE_V1_FINDINGS.md](STABLE_BASELINE_V1_FINDINGS.md).

| Final classification | Count |
|---|---:|
| CLOSED | 31 |
| CLOSED — REVIEWED ARCHITECTURAL DECISION | 1 |
| CLOSED FOR BASELINE — EXTERNAL ACTIVATION OUT OF SCOPE | 3 |
| Unresolved | 0 |
| Total | 35 |

## Production infrastructure boundaries

- Redis persistence, clustering/failover or managed service;
- MySQL HA, backups, restore rehearsal and migration privileges;
- TLS termination, immutable registry/release and private-volume operations;
- centralized logs, metrics, alerts and incident routing;
- live SMTP/provider credentials, reputation, quota and availability;
- verified HikCentral/WhatsApp contracts and controlled activation.

People accepts an external Redis URL, exposes health/readiness, emits request IDs and safe fields, records durable jobs/deliveries, bounds SMTP to ten seconds, reports failure truthfully and supports activation resend. These are sufficient application hooks.

## Future product enhancements

AM/PM half-day segments, leave entitlement ledgers, complex shifts/breaks, durable email queues, additional provider adapters, centralized IAM/SSO, and Voice/CRM integration remain roadmap work. Exact `0.5`-day persistence and current attendance interaction are correct without AM/PM semantics.

## Readiness

**Phase A — COMPLETE**
**Phase B — COMPLETE**
**Phase C — COMPLETE**
**Phase D — COMPLETE**
**Phase E — COMPLETE**
**Phase F — COMPLETE**
**Phase G — COMPLETE**
**Phase H — COMPLETE**

Final decision: **PHASE A–H COMPLETE — APPLICATION STABLE BASELINE READY, SUBJECT TO DOCUMENTED DEPLOYMENT RESPONSIBILITIES AND OPTIONAL PROVIDER ACTIVATION**.
