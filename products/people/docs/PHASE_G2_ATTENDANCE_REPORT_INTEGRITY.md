# Phase G2 Attendance and Report Integrity

## Architecture found

`employee_checkins` is the self-service session ledger. `attendance` is the daily reporting record and remains the target for HikCentral mapped imports. Employee identity and tenant ownership come from authenticated server context and tenant-owned employee rows. Application business dates use Asia/Kolkata.

## Geofence and GPS policy

Office coordinates and the base radius remain application configuration. `company_profile.gps_fence` is the trusted tenant switch: an explicit false value disables enforcement, while a missing profile enforces it. Request fields cannot bypass enforcement. Latitude, longitude, radius and accuracy must be numeric and finite; coordinate ranges are -90..90 and -180..180. Accuracy must be 0..50 metres and adds at most 25 metres to the configured radius. The server computes Haversine distance and accepts the exact effective boundary.

## Session invariants

Check-in locks the tenant employee row, requires Active status, rejects approved full-day leave, enforces the daily three-session limit, and rejects any existing open session. Migration `011_phase_g2_attendance_integrity` adds a nullable open employee key and a unique `(tenant_id, open_employee_id)` index as the database race guard. Checkout locks the same employee and open session, clears that key atomically, and never overwrites a completed checkout. A retry returns the latest completed session as already checked out.

Open-session lookup is independent of the current calendar date, so an overnight session closes normally and WFH duration is assigned to its check-in business date. Checkout must be at or after check-in. Historical rows are retained and no checkout timestamps are fabricated.

## Leave, resignation and imports

Approved leave of at least one day blocks self-service check-in. Existing half-day leave remains compatible with attendance because the repository has no morning/afternoon attendance policy; fractional values remain Decimal-backed. Employee row locking serializes check-in with G1 leave approval and durable resignation processing. Resigned or inactive employees cannot start sessions, though they may close an already open session. Historical attendance is preserved.

HikCentral continues to resolve tenant integration credentials and an explicit F3 external employee mapping before writing the tenant-owned daily attendance row. Unmapped identities are skipped; no employees are created and provider identifiers never become local primary keys.

## Reports

Daily, weekly, monthly, outbound and deterministic chatbot attendance reports are tenant scoped. Metrics labelled employees use distinct employee IDs, while check-in dashboards continue to expose sessions. Active employees form the report population. Approved leave is excluded from absence. Open sessions do not contribute completed work hours; WFH hours sum completed sessions only. Business-day defaults use the existing Asia/Kolkata convention, including month and midnight boundaries.

## Migration and validation

Migration 011 refuses ambiguous legacy data containing more than one open session for a tenant employee and requires operator review. Otherwise it preserves all history, backfills only the open-session key, adds the unique guard and adds a tenant/date/employee reporting index. The migration runner remains rerunnable through its migration ledger.

Focused G2 tests cover coordinate and accuracy bounds, explicit disable and fail-closed defaults, exact geofence boundaries, timestamp order, historical preservation, real concurrent inserts, tenant isolation, overnight lookup, distinct report semantics and F3 mapping preservation.

## Known limitations and Phase H

The product has no defined half-day time segment or complex overnight shift schedule, so G2 preserves half-day attendance compatibility and closes the most recent authoritative open session. Break-time policy remains unchanged. Distributed rate limiting, trusted proxy policy, container/environment completeness, readiness redesign, migration startup enforcement, broader SMTP operations, observability, MySQL driver consolidation, documentation cleanup and GitHub Actions runtime upgrades remain Phase H work.
