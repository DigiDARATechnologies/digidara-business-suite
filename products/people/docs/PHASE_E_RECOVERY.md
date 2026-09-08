# Phase E — Schema, identity and transactional recovery

Scope: K4, K5, PSC-01, PSC-04, N20, and onboarding delivery/recovery from N18.

## Starting state

Verified before edits: product/people, clean working tree, HEAD
b9069a4c7b695a4aa8692f4f184ffed049b9088c. Phases A (27f75cc), B (72012f8),
C (7b56106), and D (b9069a4) are ancestors. Changes remain uncommitted.

## Inspection and schema authority (K4)

Inspected db.py, migration runner and versions 001–004, startup in app.py,
Docker/Compose startup contract, migration rehearsal utility, request DDL in
settings/checkin/admin_payroll, and all three backend/database SQL scripts.
Repository searches found no additional supported legacy backend schema writer.
Also inspected auth, employees, attendance, documents, leave, payroll/approvals,
audit_service, password_reset, session issuance, and the profile/credential UI.

| Former mechanism | Objects / purpose | Disposition |
| --- | --- | --- |
| db.init_db | 19 base tables and compatibility columns, plus admin creation and email-based user relinking | DDL moved into ordered baseline; admin provisioning separated; relinking removed |
| Migrations 001–004 | Tenant foundation, indexes, reset challenges, refresh/session triggers | Preserved unchanged |
| Settings requests | user_settings/company_profile creation and support_email probing | Removed; migrations guarantee schema |
| Check-in requests | work_mode and nullable coordinates | Removed; baseline/reconciliation guarantee schema |
| Payroll requests | allowance audit columns | Removed; baseline/reconciliation guarantee schema |
| Standalone SQL | Old check-in setup/session additions and unused payment tracking extension | Marked historical reference only; no current API depends on optional payment tracking columns |

Production schema authority is backend/migrations/. New ordered baseline
000_legacy_schema_baseline captures historical prerequisites that 001 requires.
Fresh databases therefore no longer need the old bootstrap DDL before migrations.
Existing installations safely record 000 without recreating their tables or
resetting data. The next reconciliation version is 005_phase_e_schema_identity.
It reconciles supported compatibility columns, adds the users.employee_id FK
when absent, enforces one user and one legacy mirror per employee, introduces
activation delivery_status and document_file_cleanup, and reconciles unambiguous
legacy mirrors and work-email divergence from users.

005 checks conflicting account/profile/membership links and legacy usernames
before identity writes. Conflicts stop migration for operator review; accounts
are never guessed, merged, or deleted. MySQL DDL auto-commits, so this is a
rerunnable ordered migration, not a claim that the entire DDL chain is atomic.
Do not drop the additive columns/tables to roll back after application writes.

The expected version is 005_phase_e_schema_identity, with six migration records
(000–005). No leave precision or calculation change was made; N10 remains deferred.

## Fresh database and upgrade procedure

From backend/, with the application schema owner's configuration:

    python -m migrations.runner

This creates/reconciles schema only. Optional first-admin provisioning:

    python -c "from services.initial_admin import provision_initial_admin; provision_initial_admin()"

Set both ADMIN_EMAIL and ADMIN_PASSWORD for initial provisioning. No credentials
means schema-only setup; a partially configured credential pair fails explicitly.
Provisioning creates employee, user, membership, and legacy mirror atomically only
when users is empty. It does not rewrite existing email links or elevate existing
roles. The compatibility entry point db.init_db runs these two steps in order.
Repeated calls do not alter existing identities. Existing app.py development
startup remains compatible; Gunicorn/Compose web startup does not automatically
migrate. Run migrations explicitly before starting the upgraded application.

For existing Phase D installations, run the same migration command before the
new code. The runner records each successful version once; reruns are no-ops.
Use a backup and resolve any reported identity conflicts before retrying an
upgrade. Validation here uses disposable MySQL only, including a non-root schema
owner with the same trigger-creation setting already used by Docker MySQL.

## Identity authority (K5) and password policy (PSC-04)

users is the authentication authority for login identifier, hash, and active
state. tenant_memberships is the tenant role/status authority. employees remains
the business profile. Authentication already used users and memberships; this
phase removes legacy-credential role reads from employee/attendance presentation
and an unnecessary legacy join in credential listing. Job-designation labels
remain sourced from employees.designation; membership roles supply only fallback
account labels when designation is absent. Admin password targeting
uses membership roles rather than the legacy users.role presentation field.

The Work Email field in profile and credential UI is the same account email;
Personal Email is separate. Credential editing now updates employee Work Email
in the same transaction. Profile account changes mirror authoritative users
fields to legacy credentials. Password updates mirror the exact same hash,
rather than independently hashing a second copy. Username/email changes preserve
session revocation; Phase B password triggers and explicit revocation remain.

employee_credentials is retained as compatibility data. Existing mirrors are
updated from users; there is no reverse synchronization or authentication fallback
to the legacy table. Historical orphan mirrors are not promoted to accounts.
Assign-credentials can create an account without a legacy mirror; no supported
reader requires it. Employee onboarding retains its required mirror atomically.

services/password_policy.py owns validation and hashing: 8–72 UTF-8 bytes.
Self-service, employee password change, admin settings, credential editing,
credential assignment, activation, reset, generated onboarding secrets, and
first-admin provisioning all use the shared policy. No extra complexity rules
were introduced. Weak and overlong administrator-installed passwords are rejected.

## Atomic onboarding and delivery recovery (PSC-01 / N18)

Before: employee committed, then user/membership/credential/token creation could
fail, leaving an orphan employee while the API returned failure.

After: employee, user, legacy mirror, membership, activation token, and required
response read share one transaction and one business commit. Each required-record
failure rolls the graph back. Duplicate users return conflict without an orphan.

Activation mail runs after commit. Creation returns 201 for valid provisioning,
with activation_email_sent, delivery_status, delivery_status_recorded, and user_id.
A failed delivery is represented as failed, never as delivered; the account
remains suspended/activation-required. Each token stores PENDING/SENT/FAILED.
If delivery-status persistence itself fails, the response exposes that fact and
the stored PENDING state remains conservative. PENDING also covers a crash or
unknown outcome; it is not evidence of successful delivery.

The existing tenant-authorized resend endpoint rotates/persists the token before
sending mail. Failure returns 503 with activation_email_sent=false; retry remains
available through Credentials. This is immediate delivery plus explicit recovery,
not a durable mail queue, automatic retry scheduler, or delivery guarantee.

## Audit and transaction boundary (N20)

Root cause: audit acquired its connection/cursor outside its exception boundary,
and cleanup could raise. Business routes consequently returned false failures
or deleted already-committed files when post-commit telemetry failed.

Standalone write_audit now contains connection acquisition, cursor creation,
execution, commit, rollback, and cleanup failure; it returns a best-effort result
and logs fixed operational events without raw exceptions. Explicit connection
callers participate in that transaction: audit does not commit, roll back, or close
the caller's connection, and execution errors propagate so the caller can roll
back atomically. No current route requires atomic audit participation.

Document upload tracks its commit boundary. A pre-commit DB failure cleans the
new file. Audit failure after commit preserves the row/file and successful result.
Replacement records cleanup of the old file in the business transaction and
attempts it after commit. Delete atomically removes the document row and records
the filename for cleanup, then attempts filesystem removal. Filesystem failure
returns business success with cleanup_pending=true; the durable cleanup row
remains available for retry. No filesystem/MySQL ACID claim is made.

Explicit bounded retry, from backend/ with the private document volume mounted:

    python -m services.document_cleanup

It processes up to 100 pending entries, checks that a file is not still referenced,
and leaves failed entries pending. Run again until no pending entries remain.
This introduces no background worker or scheduler. Cleanup filenames are internal;
there is no public cleanup endpoint or exposed filesystem path.

A lost commit acknowledgement is inherently ambiguous. Upload retains the file
in that case, even when the API must report failure, to avoid deleting potentially
committed content. An operator may need to reconcile such files. Process death
between file persistence and DB commit can also leave an unreferenced file; a
full filesystem transaction/journal is outside this bounded fix.

Structurally identical fixes move employee-update result reads and login profile
reads before commit; settings preference reads likewise precede commit. Cleanup
in affected routes cannot mask committed success. Existing leave notification
failures were already isolated after commit; Phase D WhatsApp remains disabled.
Payroll/approval/settings post-commit audits gain the contained service contract.

## Validation evidence

The focused suite covers fresh schema, pre-E upgrade/data preservation, rerun
metadata, three session triggers, bootstrap idempotency, conflict rejection,
DML-only runtime requests, all password writers, legacy divergence, revocation,
work-email/mirror consistency, complete onboarding graph, required-record failure
injection, post-commit mail failure/resend, seven audit failure stages, explicit
transaction audit, upload/delete/replacement compensation, and lost commit ACK.

Targeted results and final regression/build counts are recorded below. Provider calls and email are mocked; tests use
synthetic records and disposable MySQL. Existing backend tests forbid external I/O.

## Deferred and limitations

No K6/N9 payroll redesign, K8 scheduler/background jobs, full N13 integration
architecture, N8 distributed limiter, N10 leave business rules, N11 geofencing,
N12 attendance/resignation race redesign, N14 report semantics, N16/N17 deployment
readiness, N19 application-wide logging cleanup, K9 driver replacement, general
UI redesign, sibling product changes, or Phase F/G/H work.

Schema conflicts need explicit operator resolution. No automatic identity merges.
Legacy compatibility table retirement is deferred. Cleanup retry is operator-run.
Mail status records submission success/failure, not confirmed inbox delivery.
Audit remains best effort and can be lost when its infrastructure is unavailable.

## File inventory

All paths below are within products/people/; no CI or sibling-product changes.

Existing files changed:

- backend/db.py — migration/provisioning compatibility entry point.
- backend/database/add_payment_tracking.sql — historical-only notice.
- backend/database/migrate_checkins_sessions.sql — historical-only notice.
- backend/database/setup_checkins_table.sql — historical-only notice.
- backend/routes/admin_payroll.py — remove runtime allowance DDL.
- backend/routes/checkin.py — remove runtime WFH DDL.
- backend/routes/settings.py — migration-only schema, shared password policy/mirror, commit/cleanup boundaries.
- backend/routes/attendance.py — employee-designation labels with membership-authoritative account fallback.
- backend/routes/auth.py — shared policy, email/mirror consistency, post-commit resend, pre-commit profile read, safe cleanup.
- backend/routes/employees.py — atomic onboarding, membership role display, identity mirrors, shared policy, safe result/cleanup boundaries.
- backend/routes/documents.py — commit-aware upload, delete/replacement compensation and pending cleanup.
- backend/services/audit_service.py — contained standalone audit and explicit transaction contract.
- backend/services/password_reset.py — shared password policy/hash helper.
- backend/tests/security/test_resend_activation.py — update the old email-in-transaction expectation to the Phase E post-commit delivery contract.

New files:

- backend/migrations/versions/000_legacy_schema_baseline.py
- backend/migrations/versions/005_phase_e_schema_identity.py
- backend/services/initial_admin.py
- backend/services/password_policy.py
- backend/services/activation_delivery.py
- backend/services/document_cleanup.py
- backend/tests/security/test_phase_e.py
- docs/PHASE_E_RECOVERY.md

No migration 001–004 changes, no frontend changes, no dependency changes, and
no CI change: full pytest already discovers the new backend test file.

## Final validation results — 2026-09-07–08

| Check | Result |
| --- | --- |
| Initial schema focus | 3 passed |
| Identity/password focus | 25 passed |
| Provisioning focus | 8 passed |
| Complete targeted suite, before final regression | 55 passed; additional lost-commit-ACK case passed separately |
| Final Phase A | 70 passed in 163.21s |
| Final Phase B | 27 passed in 63.36s |
| Final Phase C | 42 passed in 131.24s |
| Final Phase D | 31 passed in 22.88s |
| Final Phase E | 56 passed in 118.96s |
| Tenancy | 23 passed in 4.69s |
| Full backend, final source and test contracts | 277 passed in 453.21s; exit 0 |
| Client existing / C / D | 9 + 8 + 8 = 25 passed |
| Python compilation / Flask import | 79 files compiled; import passed; AI_SQL_ENABLED=false |
| npm ci | Passed offline, lifecycle scripts enabled, 297 packages installed |
| npm run build | Passed, 3,308 modules, 18.81s |
| Compose config --quiet | Passed with synthetic temporary configuration |
| Docker image builds | BLOCKED by known offline dependency availability; not retried after the Phase D offline pip/npm failures |
| git diff --check | Passed |

The first transaction-focused test run exposed two assertions expecting raised
exceptions; the application intentionally returns HTTP 500 through its registered
error handler. Those assertions were corrected to check HTTP status and retained
DB/file invariants. The complete targeted and final Phase E runs above are green.

Fresh and pre-E upgrade scenarios run as a non-root schema owner. Fresh schema
reaches six recorded versions ending at 005, preserves all three session triggers,
and boots the current application. Upgrade preserves synthetic profile/hash data
and restores supported compatibility columns. Migration reruns preserve version
records/timestamps. Conflict injection stops reconciliation without merging data.
A runtime account granted only SELECT/INSERT/UPDATE/DELETE successfully exercises
settings, company, check-in, and payroll requests.

Existing frontend bundle-size and Browserslist warnings remain. No packages were
changed to bypass offline image-build failures. Current-source Python tests use
the existing cached backend image as a dependency runtime with source mounted read-only.


Additional disposable runtime smoke passed using the exact db.py from committed
Phase D HEAD, rather than only the migration test's constructed compatibility
schema. It ran old bootstrap plus migrations 001–004, upgraded through the new
runner as a non-root schema owner, preserved account IDs/email/password hash,
confirmed six migration records and rerun no-op, and successfully logged into the
current Flask application with that existing synthetic administrator account.
The smoke used its own schema and is not counted among the 56 Phase E pytest cases.


Final compatibility review confirmed that the profile UI's Role input is labelled
Job Role / Designation and must retain its business label. Employee/attendance
responses therefore prefer employees.designation and use membership account labels
only as fallback; they never read legacy credentials for either. The targeted
legacy-authority regression passed again with a Software Engineer designation.
The initial full-suite attempt was stopped after 51% with no failures so that
this correction could be included. The separate A–E and tenancy results above
precede that final display-only correction; the completed full-suite result below
validates all tests against the final source. The first completed full run then reported 275 passed and two outdated resend
unit-test failures. Their fake cursor lacked the token ID and their expectation
required SMTP failure to undo a token transaction. The tests now assert commit
before sending and a separately recorded SENT/FAILED status; all four resend
tests passed with networking disabled. The completed full rerun passed all 277 tests after those contract-test corrections.


## Final repository and cleanup status

Phase E implementation and final validation are complete. Final full backend:
277 passed, zero failed, zero skipped. Client: 25 passed, zero failed, zero skipped.
The full count includes all phase and tenancy cases; separate counts are not
additive unique tests. The complete full rerun confirms the final source, including
the job-designation compatibility correction and updated resend contract tests.

Final scope: 14 existing files modified, eight new files (22 total). Tracked-file
diff is 229 insertions and 857 deletions; that stat excludes the eight new files
listed above. git diff --check passes. No staged changes. Branch remains
product/people at b9069a4c7b695a4aa8692f4f184ffed049b9088c.

Disposable test containers, MySQL database volume, isolated network, temporary
frontend build/npm copy, synthetic Compose configuration, and exact-upgrade smoke
files were removed. No real Groq, WhatsApp, HikCentral, SMTP, or production database
was contacted. No sibling products, frontend, dependencies, CI, or migrations
001–004 changed. Nothing committed, pushed, merged, or deployed. Phase F was not
started. Changes are ready for review.
