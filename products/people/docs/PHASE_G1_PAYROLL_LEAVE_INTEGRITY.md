# Phase G1 — Payroll and leave data integrity

## Starting state and discovered model

Work began on `product/people` at `44db927f308eaa4196d641781eed0512ac954454` with a clean tree and migrations through 009. The reported backend baseline was 470 tests.

The repository had two competing payroll calculations. `payroll` contained the complete salary result: basic salary, HRA, allowances, PF, TDS, deductions, net salary, status and payment date. `payments` independently accepted or calculated basic salary, bonus, deductions and net salary, then changed directly from Pending to Paid. Both generation routes used binary floating-point. `payroll` had employee/month uniqueness without tenant in the named key, and finalized values remained editable.

`leave_requests` stored `total_days` as `INT`. The apply route calculated a Python `0.5`, which MySQL could coerce to an integer. Approval allowed arbitrary movement back to Pending, cancellation deleted pending history, and overlap checks did not exist. No leave balance or entitlement ledger exists.

## Canonical payroll and settlement

`payroll` is now the authoritative compensation calculation. Its lifecycle preserves existing API terminology:

- `Pending`: editable calculated draft.
- `Finalized`: immutable calculation; additive corrections may be recorded.
- `Paid`: terminal state with one linked settlement.

`payments` represents settlement/history. New payment creation requires a tenant-owned payroll ID and ignores client monetary fields. Existing payment rows remain preserved with `payroll_id=NULL` and `legacy_unlinked=1`; Phase G1 does not fabricate historical links. A unique payroll foreign key prevents duplicate settlement. Settlement locks the payroll row, finalizes Pending payroll when invoked through the compatible process endpoint, computes authoritative payable value, inserts the payment and marks payroll Paid in one transaction. Repeated and concurrent calls return the same payment without paying twice.

All money validation uses `Decimal`, rejects booleans, NaN, infinity, invalid and negative inputs, and rounds half-up to two decimal places. The invariant is deductions = PF + TDS and net = basic + HRA + allowances - deductions. Negative net is rejected. Generation uses database uniqueness and `INSERT IGNORE` for idempotent concurrency.

Finalized and Paid calculations cannot be edited. `payroll_adjustments` stores immutable CREDIT/DEBIT rows with positive exact amount, required reason, tenant/payroll scope, actor and timestamp. Adjustments are allowed only while Finalized; Paid payroll corrections are rejected and require an external accounting correction policy. Original monetary columns never change. Payable is finalized net plus credits minus debits and cannot be negative. No adjustment delete/update API exists.

Endpoints added or changed:

- `POST /api/admin/payroll/{id}/finalize` performs an idempotent finalization.
- `GET|POST /api/admin/payroll/{id}/adjustments` lists or appends safe immutable adjustments.
- Existing admin process routes atomically settle authoritative payroll.
- `POST /api/payments/` requires `payroll_id` and is idempotent.
- Legacy `/api/payroll/calculate`, history and lock now use `payroll`, removing the competing calculation source.

Existing `payroll.manage`, `payroll.finalize`, `payroll.read`, and employee self-read permissions remain. Every employee, payroll, adjustment and payment lookup is tenant-scoped. Foreign identifiers return 404 or a fixed rejection.

## Leave integrity

Migration 010 changes `leave_requests.total_days` to `DECIMAL(5,2)`. Existing positive whole-day history converts deterministically. Preflight rejects pre-existing non-positive or ambiguous fractional rows for operator review rather than silently rewriting them.

Request duration is parsed exactly with `Decimal`. Positive half-day increments are syntactically accepted, but date calculation enforces current product semantics: a same-day request may be exactly 0.5 or 1; multi-day requests must equal the count of non-holiday calendar days. Quarter days, zero, negative, NaN, infinity and duration/date mismatches are rejected. No first-half/second-half distinction exists, so two half-day requests for the same date overlap; Phase G1 does not invent session semantics.

Applying leave locks the tenant employee row before querying overlapping Pending/Approved requests and inserting. This serializes concurrent requests for the same employee. Rejected and Cancelled requests do not block new applications. Approval locks the leave, is idempotent when repeated, rechecks overlap, and permits only Pending to Approved/Rejected. Cancellation changes Pending or Approved to Cancelled, preserves history, and is idempotent. Rejected and Cancelled are terminal.

There is no leave balance/entitlement ledger, so Phase G1 does not claim or fabricate available balances. Approved leave is represented by the authoritative request duration. Rejection consumes nothing; cancellation preserves the reversed historical request. Because there is no separate balance row, repeated transitions cannot double-consume or reverse a balance.

## Migration 010

`010_phase_g1_payroll_leave_integrity`:

- converts leave duration to exact decimal;
- adds payroll finalization timestamp and actor;
- adds tenant/employee/period and tenant/payroll uniqueness;
- links new settlements to tenant payroll with one settlement per payroll;
- preserves old payments as explicitly unlinked legacy rows;
- creates immutable tenant-scoped payroll adjustments.

The migration supports fresh databases, F4 upgrades and direct reruns. Existing payroll, payment and leave rows are preserved; no historical relationships are inferred.

## Validation

| Check | Result |
| --- | --- |
| Targeted G1 | 64 passed in 30.19 seconds |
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
| Combined stabilization regression | 500 passed in 496.94 seconds |
| Full backend | 534 passed in 512.61 seconds |
| Python compile | 97 files passed |
| Flask import/health | Passed; `/api/health` returned 200 |
| Compose | `docker compose config --quiet` passed with synthetic settings |
| Docker build | Blocked because `python:3.12-slim` was not cached; no pull or retry attempted |
| Fresh DB / F4 upgrade / rerun | Passed under migration tests; existing rows preserved |
| Half-day storage/API | `0.50` persisted as DECIMAL and serialized as `0.5` |
| Payroll concurrency | Two concurrent settlements created exactly one linked payment |
| Leave concurrency | Two concurrent overlapping submissions created exactly one request |
| Two-tenant isolation | Foreign employee, payroll, payment, adjustment and leave identifiers rejected |
| Client | Not run because frontend remained unchanged; previous baseline is 25 |

All database tests use disposable MySQL and synthetic data. External-I/O guards prevent HikCentral, WhatsApp, SMTP, Groq and production access.

## Limitations and deferrals

There is no leave balance ledger, partial-payment model, accounting reversal workflow, or half-day session distinction. Existing unlinked payment history remains read-only legacy data. API JSON continues serializing monetary decimals as numbers for frontend compatibility, while calculations and storage remain fixed-point.

G2 remains deferred: geofence policy, GPS accuracy, attendance/check-in concurrency, broader attendance/leave interaction, resignation races, overnight checkout and deterministic attendance/report semantics. H remains deferred: distributed rate limiting, proxy trust, deployment DB readiness, migration startup redesign, Docker completeness, broad observability, driver consolidation, CI runtime changes and general documentation cleanup.

No commit, push, merge, deployment or live-provider contact is performed.
