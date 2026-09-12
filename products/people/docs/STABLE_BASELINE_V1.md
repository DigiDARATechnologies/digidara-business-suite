# DigiDARA People — Stable Baseline V1

## Purpose and scope

This baseline records the result of stabilization phases A–H2. It is the controlled foundation for subsequent development. It is not a production deployment claim, a zero-defect guarantee, an unlimited-scale claim, or an assertion that optional integrations and future SaaS capabilities are complete.

## Architecture

The React/Vite client is served by Nginx, which proxies `/api/` to Flask/Gunicorn. MySQL is authoritative for tenants, identities, HR data, migrations and durable jobs. Redis provides shared rate-limit counters. One dedicated scheduler claims durable work; web workers do not schedule jobs. Ordered migrations currently end at `011_phase_g2_attendance_integrity`.

## Security and tenancy

Authenticated tenant membership is the authority for tenant context. RBAC protects administrative operations and tenant-qualified database queries prevent cross-tenant reads and writes. Refresh sessions rotate, retain digest-only replay evidence and revoke compromised families. Password reset and activation tokens are one-time, bounded and never logged. Private files use randomized server-owned paths and authenticated delivery.

Production configuration rejects missing/placeholder secrets, wildcard credentialed CORS, memory rate limiting and ambiguous proxy trust. Only one configured trusted proxy hop may affect client IP or scheme. Requests receive server-generated correlation IDs; logs and error responses omit tokens, credentials, payloads and raw exception details.

## Data integrity

Employee provisioning is transactional and post-commit mail status is truthful. Payroll is the calculation authority; finalized payroll is immutable and linked payments represent settlement while legacy unlinked history stays identifiable. Monetary values use Decimal/fixed precision. Leave supports exact half days with transactional approval/cancellation and overlap protection.

Self-service attendance uses a tenant employee session ledger with one open-session database guard, transaction locks, bounded geofence accuracy and overnight checkout. Inactive employees cannot start attendance. Reports count distinct employees where the metric means employees, use active populations and application-local dates, exclude approved leave from absence, and count completed work durations only.

## AI and integrations

Deterministic chatbot handlers are permission- and tenant-scoped. Submitted conversation history is not forwarded externally and generated SQL stays disabled. Optional model fallback is bounded by configuration.

Integration settings belong to tenants, secret references are separated from metadata, and provider identities require explicit F3 mappings. Durable job occurrence/attempt ledgers, claims and retries protect background execution. Webhook and delivery primitives are idempotent. WhatsApp transport remains fail-closed because the repository does not yet contain a complete safe provider contract and destination-verification operation; this is containment, not operational delivery.

## Runtime and operations

The canonical build context is `products/people/`. Backend startup runs migrations once before Gunicorn. `/api/health` is liveness; `/api/ready` requires MySQL and the current migration. The scheduler refuses stale schema. Compose provides MySQL, ephemeral Redis, backend, scheduler and frontend health/dependency ordering. SMTP has a bounded timeout and does not roll committed business state back on delivery failure.

CI uses Python 3.12, Node 22, MySQL 8.4 and disposable Redis. It runs the backend suite once, client privacy/session tests, frontend production build, configuration/secret checks, Compose parsing and both product-root Docker builds. Official action majors use Node 24 runtimes. Hosted CI is authoritative only after the change is pushed and completes there.

## Stable Baseline acceptance

| Area | Acceptance evidence | Result |
|---|---|---|
| Security | Tenant/RBAC/session/reset/private-file/config/proxy/rate-limit suites | Met |
| Data integrity | Migrations, transactional provisioning, payroll, leave, attendance and report suites | Met |
| AI | Tenant-scoped deterministic handlers, privacy and generated-SQL checks | Met |
| Integrations | Tenant config, mappings, durable jobs, idempotency and fail-closed outbound tests | Met with containment |
| Operations | Image builds, MySQL/Redis stack, liveness/readiness, scheduler and packaging checks | Met |
| Quality | Backend/client regression, frontend build, Compose and diff checks | Met: 639 backend and 25 frontend tests passed; compile, import, health/readiness, Compose, image builds, migrations, and disposable-stack smoke checks passed |

## Dependency disposition

Python dependencies remain pinned. `mysql-connector-python` is the primary application, migration, readiness, scheduler, script and test client. PyMySQL remains an active production dependency only for legacy `admin_payroll` and `notifications` routes with established dictionary cursor behavior; forced consolidation was rejected as unnecessary regression risk. PostgreSQL support is isolated to optional HikCentral execution. Frontend package ranges and lockfile remain unchanged; `npm ci` is the reproducible authority.

## Known limitations

- Compose Redis is single-instance and ephemeral; production availability design is environment-owned.
- Centralized log transport, metrics and alerting are not included.
- WhatsApp delivery is intentionally unavailable until a reviewed provider contract exists.
- SMTP has no durable queue or automated delivery retry.
- HikCentral still depends on a legacy PostgreSQL source contract, though tenant ownership and mappings are enforced.
- Half-day leave has no AM/PM segment semantics.
- Two MySQL drivers remain for justified legacy cursor behavior.
- Restore, registry, TLS termination and infrastructure HA procedures must be supplied and rehearsed by the deployment environment.

See the [finding matrix](STABLE_BASELINE_V1_FINDINGS.md) and [release checklist](STABLE_BASELINE_V1_RELEASE_CHECKLIST.md). Final H2 validation supports **READY WITH ACCEPTED LIMITATIONS**.
