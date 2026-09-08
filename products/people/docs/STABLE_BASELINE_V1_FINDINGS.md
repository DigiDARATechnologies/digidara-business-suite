# Stable Baseline V1 finding matrix

Severity and priority reproduce the stabilization program's working classification. Evidence points to the implementation phase documents and focused suites. `CONTAINED` means unsafe behavior is blocked while optional functionality remains unavailable. `ACCEPTED LIMITATION` means the remaining design is understood and bounded.

| ID | Severity | Priority | Finding | Status | Phase / evidence | Remaining limitation |
|---|---|---|---|---|---|---|
| K1 | Critical | P0 | Authentication trust boundary | CLOSED | A; `test_phase_a.py` | None identified |
| K2 | Critical | P0 | Tenant ownership enforcement | CLOSED | A/C; tenancy suites | None identified |
| K3 | High | P1 | Private employee-file access | CLOSED | C/E; document security tests | Storage operations remain deployment-owned |
| K4 | Critical | P0 | Conflicting schema authorities | CLOSED | E; migrations 000–005 and migration tests | Applied migrations remain immutable |
| K5 | Critical | P0 | Duplicate identity authorities | CLOSED | E; identity/recovery tests | Legacy compatibility columns remain |
| K6 | Critical | P0 | Payroll/payment authority ambiguity | CLOSED | G1; payroll integrity suite | Legacy unlinked payments remain explicitly identifiable |
| K7 | High | P1 | Unsafe/unreachable chatbot flows | CLOSED | D; chatbot privacy/intent tests | External fallback remains bounded |
| K8 | Critical | P0 | Scheduler and outbound reliability | CONTAINED | F1–F4; job/delivery suites | WhatsApp transport intentionally unavailable |
| K9 | Medium | P2 | Multiple MySQL clients | ACCEPTED LIMITATION | H2 dependency review | Connector/Python is primary; two legacy routes retain PyMySQL cursor semantics |
| K10 | High | P1 | Documentation drift | CLOSED | H2; README, operations, matrix and checklist | Historical reports intentionally retain historical wording |
| N1 | Critical | P0 | Public/auth route bypass | CLOSED | A; auth middleware tests | None identified |
| N2 | Critical | P0 | Cross-tenant object access | CLOSED | C; two-tenant API tests | None identified |
| N3 | High | P1 | Inconsistent RBAC | CLOSED | A/C; permission matrix and authorization suites | None identified |
| N4 | Critical | P0 | Refresh-token replay/session lifecycle | CLOSED | B; refresh rotation/replay tests | Client stores tokens per existing application design |
| N5 | Critical | P0 | Password reset and activation safety | CLOSED | B/E; reset and activation tests | Email delivery has no durable retry queue |
| N6 | High | P1 | Public or predictable private files | CLOSED | C/E; private path/download tests | Backup encryption is deployment-owned |
| N7 | High | P1 | Tenant mixing in aggregate queries | CLOSED | C; domain isolation tests | None identified |
| N8 | High | P1 | Process-local limits and proxy spoofing | CLOSED | H1; runtime hardening tests | Redis availability topology is deployment-owned |
| N9 | Critical | P0 | Payroll arithmetic/lifecycle races | CLOSED | G1; Decimal, finalization and settlement tests | None identified |
| N10 | High | P1 | Leave precision/lifecycle errors | CLOSED | G1; fractional leave and concurrency tests | AM/PM half-day semantics are not defined |
| N11 | High | P1 | Geofence bypass and accuracy expansion | CLOSED | G2; geofence boundary tests | Office coordinates remain application configuration |
| N12 | High | P1 | Attendance/resignation races | CLOSED | G2; session concurrency tests | No complex shift scheduler |
| N13 | Critical | P0 | Global/unsafe outbound integrations | CONTAINED | D/F2–F4; ownership/delivery tests | Provider transport remains fail-closed |
| N14 | High | P1 | Non-deterministic report semantics | CLOSED | G2; distinct employee/report tests | Business-specific break rules are absent |
| N15 | Critical | P0 | HR data forwarded to AI | CLOSED | D; chatbot privacy tests | Explicit bounded prompt fallback may use configured provider |
| N16 | High | P1 | Incomplete Docker/runtime contract | CLOSED | H1; both image builds and stack smoke | Image registry/release process is environment-owned |
| N17 | Critical | P0 | Liveness/readiness/migration ambiguity | CLOSED | H1; readiness tests and startup script | Migration owner must retain DDL/trigger privileges |
| N18 | High | P1 | Untruthful SMTP outcomes | CLOSED | E/H1; delivery tests and timeout | No durable email queue |
| N19 | High | P1 | Sensitive/unstructured logging | CLOSED | D/H1; redaction/request-ID tests | Central log transport and metrics are absent |
| N20 | Critical | P0 | Partial transactional recovery | CLOSED | E; rollback and cleanup tests | Operational reconciliation still requires monitoring |
| PSC-01 | Critical | P0 | Non-atomic employee provisioning | CLOSED | E; concurrent provisioning tests | Email is post-commit by design |
| PSC-02 | High | P1 | Distributed throttling/proxy trust | CLOSED | H1; Redis/proxy tests | Single Redis instance in Compose |
| PSC-03 | High | P1 | Overnight checkout failure | CLOSED | G2; overnight tests | Most recent authoritative open session is used |
| PSC-04 | Critical | P0 | Credential/identity recovery inconsistency | CLOSED | E; activation and recovery tests | Legacy credentials retained for compatibility |
| PSC-05 | Critical | P0 | Provider ID/outbound trust boundary | CONTAINED | F2–F4; mapping/webhook suites | Unsafe delivery remains disabled |

Totals: **31 CLOSED**, **3 CONTAINED**, **1 ACCEPTED LIMITATION**, **0 DEFERRED**.
