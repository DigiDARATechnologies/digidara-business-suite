# Stable Baseline V1 End-to-End Validation

Date: 2026-09-09  
Branch: `product/people`  
Starting revision: `ff9ac3c08bc6708aceb96c0570c2f1538b23e582`

## Decision

**E2E VALIDATED WITH ACCEPTED LIMITATIONS**

The existing People application is ready for Shared Identity Phase 1. One fresh-deployment blocker was found and fixed. No security, tenant-isolation, data-integrity, or live-provider defect remains open.

## Environment and scope

Validation used Python 3.12 and Node 22 containers, disposable MySQL 8.4 and Redis 7.4, the production backend and frontend images, and the five-service Compose stack on `localhost:18080`. SMTP, HikCentral, WhatsApp, and other outbound providers were disabled. Automated HTTP/SQL tests, concurrency tests, migration checks, runtime probes, and in-app browser journeys covered admin, HR authorization, employee/self-service, authentication, sessions, employees, attendance/geofence, leave, payroll/settlement, performance, documents, reports, resignation, scheduler jobs, integrations, chatbot, mail behavior, RBAC, and tenant isolation.

## Evidence

| Area | Result | Evidence |
|---|---|---|
| Focused E2E regression | Passed | 519 passed, zero skipped |
| Full backend regression | Passed | 639 passed in 539.50 seconds, zero skipped |
| Post-fix entrypoint/H1 regression | Passed | 40 passed |
| Client lifecycle/privacy | Passed | 25/25 with Node 22 |
| Frontend production image | Passed | Multi-stage Vite/Nginx image built |
| Python compile and Flask import | Passed | Direct Python 3.12 container checks |
| Compose | Passed | Configuration valid; all five services healthy |
| Liveness/readiness | Passed | Proxied health and readiness returned HTTP 200 |
| Migrations | Passed | Fresh database applied `000` through `011` |
| Browser UI | Passed with P3 observations | Fresh admin login, dashboard, employees, attendance, payroll history, resignation, and deterministic chatbot rendered and loaded |

## Flow results

- Authentication and sessions: login, refresh rotation, replay detection, logout/logout-all, credential-event revocation, disabled accounts, demotion, and stale client generations passed automated coverage. Fresh Compose admin login passed in the browser after the entrypoint correction.
- Tenant isolation and RBAC: cross-tenant negatives passed for employees, credentials, attendance, leave, payroll, documents, integration settings, external mappings, reports, and chatbot data. Employee/HR/admin authorization boundaries passed.
- Employees and ESS: provisioning, profile access and allowed edits, protected-field rejection, private profile images/documents, inactive behavior, and retained history passed. A synthetic employee was created successfully in the browser while disabled SMTP truthfully left activation delivery unavailable.
- Attendance and reports: check-in/out, geofence validation, duplicate/open-session concurrency, repeated and overnight checkout, leave/inactive rules, completed-session hours, active-population semantics, and tenant-scoped summaries passed.
- Leave: submit/review/approve/reject/cancel, overlap protection, idempotency, concurrency, tenant isolation, and exact 0.5-day persistence passed. No leave-balance ledger was inferred.
- Payroll and payment: generation, finalization, immutable monetary history, adjustments, Decimal handling, settlement idempotency/concurrency, ownership, paid state, and unlinked legacy-payment handling passed.
- Performance, documents, resignation, and notifications: implemented CRUD/access boundaries, private file lifecycle, offboarding history, durable resignation jobs, and truthful mocked mail success/failure behavior passed.
- Scheduler and integrations: dedicated scheduler ownership, schema gating, durable claims, retries/idempotency, tenant-owned configuration, mapping isolation, webhook verification/replay protection, and delivery ledger behavior passed. Disabled HikCentral failed closed into durable retry; WhatsApp remained blocked.
- Chatbot: deterministic employee, attendance, leave, payroll, workforce, and resignation handlers passed scoping and permission tests. Browser workforce output came from local data. Generated SQL remained disabled and chat history was not externally forwarded.

## Defects

### Fixed

**E2E-01 — P1 — Fresh Compose administrator was not provisioned.** The production entrypoint applied migrations and started Gunicorn without calling the existing initial-admin provisioner. A fresh database therefore had a tenant but no user, and the configured administrator could not log in. The entrypoint now provisions the first administrator after migrations and before Gunicorn. Provisioning remains transactional, idempotent, and conditional on an empty user table. A regression test locks the required startup order.

### Accepted observations

- **E2E-02 — P3:** the dashboard chart emits transient negative-size console warnings during layout.
- **E2E-03 — P3:** the add-employee dialog emits a missing accessible-description warning.

Counts: P0 0, P1 1 fixed, P2 0, P3 2 accepted. No blocker remains for Shared Identity Phase 1.

## Remaining limitations

The Stable Baseline V1 limitations remain: fail-closed outbound providers, single-node Compose Redis, no centralized logging/metrics, no durable SMTP queue, the legacy HikCentral source contract, no AM/PM half-day distinction, and environment-owned HA, TLS, backup, and restore controls. Employee browser activation was not completed because outbound mail was intentionally disabled; its activation/login and employee ESS behavior passed isolated automated tests. No production deployment is implied by this decision.
