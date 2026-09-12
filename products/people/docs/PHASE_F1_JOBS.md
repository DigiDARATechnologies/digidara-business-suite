# Phase F1 — Background job reliability foundation

## Scope and starting state

- Branch: product/people.
- Starting HEAD: d6c785ebad4a781e9ac2efba3cd446b9aa3fccbe.
- Initial git status: clean. Phase A–E and the CI trigger-alignment commit were present.
- Only products/people files are changed. No frontend changes.
- F1 only. No commit, push, merge, deployment, production database, or live integration access.

## Inventory before implementation

| Job | Function / registration before | Scope and side effects | Reliability before |
| --- | --- | --- | --- |
| HikCentral sync | scheduler.sync_hikcentral registered in production; app.auto_sync registered only under direct Flask startup | Configured legacy owner; PostgreSQL read, employee/attendance writes | Attendance dedupe, but no durable occurrence, cross-process claim, or retries; raw provider errors logged |
| Due resignation | services.resignation_service.auto_process_resignations; app.auto_process_all_resignations only under direct Flask startup | Active tenants; employee and resignation status changes | Production registration missing; wrapper missing DB import; transaction present, but no row locking or run history |
| Daily WhatsApp report | app.auto_send_attendance_report only under direct Flask startup | Active tenants; Phase D sender already rejects unowned destinations before report assembly | Production registration missing; wrapper missing DB import; no durable skipped result |
| Document cleanup | Explicit compensation retry helper | Local private files and cleanup ledger | Deliberately manual; not an existing automatic job and not registered in F1 |
| Payroll / leave | Request handlers and calculations | Tenant business records | No existing scheduled function discovered; no new business schedule invented |

The production Compose scheduler already used python scheduler.py; Gunicorn imports app:app and never ran the direct-start scheduling block. Two registration architectures therefore diverged.

## Durable schema — migration 006_phase_f1_job_runs

The next number was determined from the existing 000–005 migration chain.

scheduled_job_runs stores one logical occurrence: id, job_key, nullable tenant_id, generated tenant_scope, scheduled_for, started_at, finished_at, status, attempt, execution_token, error_summary, next_attempt_at, created_at, updated_at. Tenant IDs match the existing BIGINT key and have a foreign key without cascading history deletion.

The unique key is (job_key, tenant_scope, scheduled_for). tenant_scope coalesces NULL to zero so global occurrences cannot evade uniqueness through MySQL NULL semantics. The runner rejects NULL for every F1 handler; the explicit global allowlist is empty.

scheduled_job_attempts retains each attempt separately, including its token, timestamps, status and fixed error code. This second table preserves failed/interrupted history after a later success. It is not a second queue or configuration store. No job payload, provider response, credential, or exception text is stored.

## Claim, transaction and retry strategy

1. Persist the occurrence before claiming. If another worker is busy, the pending occurrence remains recoverable.
2. Acquire MySQL GET_LOCK with zero wait on a hash of database, job key and tenant. It serializes the same job within one tenant, including distinct occurrences; different tenants have independent locks.
3. SELECT FOR UPDATE the occurrence. Terminal success, skip or exhausted failure cannot execute again. Future occurrences and delayed retries wait.
4. Commit running status, increment the attempt, and append an attempt record before invoking the handler.
5. Keep the session lock and use that same connection for handler writes. Handlers must not commit, reconnect or close the connection.
6. Commit handler mutations and successful completion together. On failure, roll back mutations, then record a failed attempt and either retryable or final failed status.
7. Release the lock only after rollback/commit cleanup, then close the connection.

Default: at most three attempts per occurrence. Failure delays are 60 and 120 seconds, checked on each 30-second wake. Success retains the original occurrence identity. Errors use fixed codes; numeric run IDs and attempts are safe log context.

A running row is recovered only after acquiring its session lock, proving the previous session no longer owns it. The unfinished attempt becomes worker_interrupted. Crashed attempts consume the attempt budget. There is no expiring lease that could steal work from a slow live worker.

If completion committed but its acknowledgment was lost, the persisted success prevents another execution. If completion did not commit, both business writes and completion roll back and recovery can retry.

## Registration and execution behavior

scheduler.register_jobs is the only APScheduler registration point. It registers one stable wake job per scheduler instance, immediately and every 30 seconds, with coalescing and max_instances=1. These in-memory options are convenience controls; MySQL provides cross-process exclusion.

Each wake first recovers up to 100 unfinished due rows, then dispatches resignation, WhatsApp containment and HikCentral. Tenant enumeration is active-only; handlers recheck scope, and HikCentral additionally rechecks configured owner in the existing sync service.

Occurrence times are canonical UTC seconds. Resignation uses the latest midnight in APP_TIMEZONE; WhatsApp uses the latest 11:30 local occurrence; HikCentral uses UTC-aligned HIKCENTRAL_SYNC_INTERVAL_MINUTES buckets (default 30, minimum 1). APP_TIMEZONE defaults to Asia/Kolkata, preserving the existing product-level schedule. This is not new tenant-owned schedule configuration.

Restart resumes persisted pending/retryable/interrupted work and dispatches the latest occurrence. It does not manufacture every historical occurrence missed while all schedulers were stopped. Resignation scans Notice Period requests due by the occurrence date in APP_TIMEZONE, keeping its cutoff stable across retries; the latest daily occurrence catches overdue requests. HikCentral retains its existing source scan. WhatsApp only records containment, so there is no missed outbound delivery to replay.

### Resignation

Due requests are joined to same-tenant employees, ordered by request ID and locked FOR UPDATE. Both status changes occur in one transaction, with the run success in the same commit. Processed requests no-op; legacy direct callers also use row locking and one transaction. Malformed foreign-tenant employee links are ignored. No records are deleted, and reason/history fields remain intact. Existing employee-status session-revocation triggers remain active.

### HikCentral

Only the active tenant matching LEGACY_INTEGRATION_OWNER_SLUG is dispatched. A queued non-owner is skipped before the provider. Scheduled sync uses the runner connection, preserving owner checks and attendance dedupe while committing attendance with the durable result. Existing direct API callers continue owning their transaction. Connection timeout is 10 seconds and PostgreSQL statement timeout is 60 seconds. Failure messages no longer contain raw provider exceptions.

### WhatsApp

The legacy wrapper enters the durable path. The existing Phase D sender returns OUTBOUND_DISABLED before reading report data or performing outbound I/O. The runner records skipped / outbound_ownership_unproven. Global recipient settings are not enabled or treated as proof of ownership.

## Process and deployment instructions

Use the existing dedicated Compose scheduler service, or run python scheduler.py from backend in a separately managed process with the same DB settings as the application. Gunicorn workers and python app.py do not start APScheduler. Development requiring jobs must also run this dedicated command.

Apply migrations before starting job execution: from backend, python -m migrations.runner (or the established deployment migration step). The scheduler does not create schema during runtime. If schema/database access is unavailable, wakes log a fixed actionable message and retry later; web request startup is independent. A scheduler initialization error exits only that explicitly dedicated process with status 1. Existing Compose restart behavior remains in place.

Compose now passes the same LEGACY_INTEGRATION_OWNER_SLUG to backend and scheduler. Optional PG values permit internal resignation processing without HikCentral credentials; an unavailable integration is recorded as a bounded failure. This does not add credential ownership or enable another tenant. The existing MySQL trigger setting is preserved.

To inspect status, query scheduled_job_runs and scheduled_job_attempts through an authorized database session. For example:

    SELECT job_key,tenant_id,scheduled_for,status,attempt,error_summary,next_attempt_at
    FROM scheduled_job_runs ORDER BY id DESC LIMIT 100;

Final failed occurrences remain terminal and visible; a later scheduled occurrence has its own bounded attempts. No automatic deletion, retention policy, manual replay endpoint, or operations UI is introduced.

## Validation

- Targeted claiming/migration/recovery subset: 18 passed.
- Targeted resignation/integration subset: 13 passed.
- Complete F1 suite plus existing scheduler regression: 41 passed (40 F1 + 1 scheduler), 49.73 seconds.
- Python compile: 82 files passed.
- Flask import and local test-client health: passed, HTTP 200, with offline networking and disposable upload paths. The initial read-only upload path check was corrected in the validation environment.
- Compose config --quiet: passed with synthetic environment values.
- Docker build: BLOCKED at offline prerequisites; python:3.12-slim is not cached and dependency access is unavailable. No image build or repeated dependency download was attempted. Tests used the existing cached backend image with current source mounted read-only.
- Client tests and npm build: not run because no frontend or build-sensitive shared files changed.
- Requested Phase A–F1 + tenancy regression: 283 passed, 0 failed, 0 skipped, 807.04 seconds.
  - Phase A: 64 passed.
  - Phase B: 27 passed.
  - Phase C: 42 passed.
  - Phase D: 31 passed.
  - Phase E: 56 passed.
  - Phase F1: 40 passed.
  - Tenancy: 23 passed.
- Fresh schema, Phase E upgrade, migration rerun and non-root schema-owner migration: passed in F1 and Phase E tests.
- Competing independent process, worker termination, rollback and recovery: passed.
- Full backend: **317 passed, 0 failed, 0 skipped**, 257.80 seconds; run once. This preserves the 277-test baseline and adds 40 F1 tests. The final run used a fresh disposable MySQL instance with tmpfs storage to reduce local setup cost; this validates application transactions, not database power-loss durability.

## Limits and explicitly deferred work

- MySQL session locks require a single authoritative MySQL server and an unpooled connection held for the full handler. They do not provide distributed fencing across database failover or multi-primary infrastructure.
- F1 handlers make transactional MySQL mutations or no-op. This runner is not an exactly-once outbound delivery mechanism; new external-write handlers require F4 idempotency/outbox design.
- A live hung process retains its lock. Provider connection/query waits are bounded; there is no general CPU watchdog or hard job runtime deadline. Other process instances can work on other tenants. One dedicated wake executes handlers sequentially.
- Missing historical ticks are coalesced to the latest occurrence; persisted unfinished runs survive restart. Long recovery backlogs drain in batches of 100.
- No scheduled payroll, leave or document-cleanup business logic was added.
- F2: tenant-owned integration configuration remains deferred.
- F3: external-ID mappings and tenant integration execution remain deferred.
- F4: webhook verification, delivery idempotency and final integration hardening remain deferred.
- Phase G/H, full readiness, attendance race redesign, rate limiting, geofence and Business Suite expansion remain deferred.

## Git and scope confirmation

All implementation and test changes remain uncommitted for review. No sibling products or client files were changed. Validation uses synthetic disposable MySQL and mocked provider data only. No production/external integration was contacted; no push, merge or deployment was performed. F1 is the stopping boundary.

## Changed files

- backend/migrations/versions/006_phase_f1_job_runs.py — durable occurrence and attempt tables.
- backend/services/job_runner.py — claiming, transactions, retries and recovery.
- backend/scheduler.py — centralized registrations, tenant dispatch and wrappers.
- backend/app.py — remove direct-start scheduler; retain compatibility imports.
- backend/services/resignation_service.py — tenant-joined row locks and transactional processing.
- backend/services/sync_service.py — caller-owned transactions, provider timeouts and safe errors.
- backend/db.py — avoid raw connection errors in scheduler logs.
- compose.yaml — shared owner setting and optional provider credentials for internal jobs.
- backend/tests/security/test_phase_f1_jobs.py — 40 F1 regressions.
- backend/tests/security/test_phase_c.py — support the scheduler's transaction connection in the existing owner mock.
- backend/tests/security/test_phase_e.py — allow the new migration while retaining schema-chain and Phase E assertions.
- backend/tests/tenancy/test_phase2a_domain_isolation.py — point scheduler inventory assertion at the centralized module; executable F1 tests verify active-tenant behavior.
- docs/PHASE_F1_JOBS.md — inventory, execution model, startup, validation and limits.

## Final review summary

- 13 People files: 9 modified and 4 new, including this report.
- Final git diff --check: clean (line-ending normalization warnings are informational).
- All disposable validation containers and MySQL storage were removed after testing.
- No commits, pushes, merges, deployments, frontend changes, sibling-product changes, or production/live integration contacts.
- F1 implementation and required backend regressions are complete. Image-build validation remains blocked by offline prerequisites. F2/F3/F4 have not begun.
