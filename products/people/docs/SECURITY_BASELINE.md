# DigiDARA People Security Baseline

## Status

This is the required technical baseline, not a claim of certification or legal compliance. Current gaps and evidence are documented in `SAAS_CURRENT_STATE_AUDIT.md`.

## Authentication and session requirements

- No production default for JWT, Flask, encryption, database, SMTP, WhatsApp, or AI secrets; startup fails closed.
- bcrypt/Argon2id through a maintained library with versioned cost; one consistent password policy and breached-password screening where available.
- Generic login/reset responses, IP/account/device-aware throttling, security-event alerts, and cryptographically secure reset tokens stored only as hashes.
- Short access lifetime; rotating refresh-token families stored hashed, with reuse detection, device/session inventory, revocation, and suspension/password-change invalidation.
- Privileged roles require MFA-ready enrollment and step-up authentication. Recovery is auditable and cannot bypass identity proofing.
- Browser token strategy receives a threat-model decision. If cookies are used: Secure, HttpOnly, SameSite and CSRF tokens. If Bearer tokens remain: strict CSP and minimized in-memory exposure; no long-lived token in localStorage.

## Authorization and tenant isolation

- Every protected request has an immutable server-resolved `TenantContext`.
- Permission, entitlement, tenant status, and row/data scope are checked server-side.
- Every tenant-owned lookup includes tenant ID, including alternate keys, counts, joins, mutations, exports, files, notifications, jobs, integrations, caches, search and AI.
- Self-service identity comes from membership/session, never request employee ID.
- Cross-tenant probes return 404 and create a masked security event. Platform access requires a separate, time-bounded, justified support workflow.
- CI blocks release on the two-tenant IDOR/BOLA matrix.

## API and application security

- Explicit production CORS allow-list; no wildcard credentials. Define trusted proxy handling before IP rate limiting.
- TLS only; HSTS at the edge; CSP, nosniff, frame-ancestors/frame protection, Referrer-Policy, Permissions-Policy. Remove obsolete `X-XSS-Protection` reliance.
- Central request validation with strict unknown-field behavior for sensitive commands; bounded pagination/body/upload sizes.
- Parameterized SQL plus reviewed allow-lists for dynamic identifiers. Least-privilege DB users, separate migration and read-only/report/AI principals.
- Consistent non-sensitive error envelopes with request IDs; no stack traces, SQL/provider error bodies, OTPs, tokens, or PII in responses/logs.
- Idempotency and transactions for payroll, provisioning, webhooks, subscription actions, exports, erasure, and jobs.

## Sensitive data and cryptography

- Maintain a data inventory/classification for salary, bank/tax/government IDs, addresses/contact, GPS/attendance, health/benefit data, documents, credentials and AI content.
- Encrypt storage/backups and selected high-risk fields with an established AEAD/envelope-encryption library and managed KMS; keys are versioned and outside the database.
- Mask/redact by role and purpose; never return whole employee rows by convenience.
- Define key rotation, re-encryption, backup, deletion and incident procedures. Never implement custom cryptography.

## File security

- Private storage only, tenant-prefixed opaque keys, no permanent public HR URLs.
- Authenticate and authorize upload/list/download/delete; verify tenant and self/manager/admin scope.
- Enforce size, extension, detected MIME/magic bytes, filename normalization, checksum, malware scanning/quarantine and content-disposition.
- Short-lived signed URL or authorized streaming; audit sensitive access; retention/legal holds apply to files and derived exports.

## Secrets and supply chain

- Secret manager/environment injection; `.env` excluded from source and never shipped. Rotate any secret whose history cannot be established.
- CI: secret scanning, dependency audit/SCA for Python and npm, lockfile integrity, SAST, lint/typecheck, tests, build and migration verification.
- Pin production dependencies and establish patch SLAs by severity; generate an SBOM for releases.
- Protect branches/releases and verify deployment artifact provenance.

## Audit and monitoring

Append-oriented events include tenant, actor/membership/role snapshot, action, resource, masked change summary, source, request/correlation ID, IP/user agent where justified, timestamp, result, approval, and AI involvement. Never log credential/token/key values or full sensitive fields.

Alert on failed-login bursts, reset/MFA anomalies, privilege changes, tenant/context switching, cross-tenant probes, bulk exports/downloads, payroll actions, sensitive settings, webhook signature failures, job failures, AI tool denials/failures, and platform support access.

## Infrastructure and operations

- Separate least-privilege web, worker, migration, and read-only credentials.
- Managed MySQL backups, encryption, point-in-time recovery, restore tests and tenant-aware disaster recovery runbook.
- Central logs/metrics/traces with access control and retention. Health endpoints disclose no topology/secrets.
- Incident response roles, security contact, severity model, evidence preservation, tenant notification decision flow and post-incident review.
- Regular access review, dependency patching, penetration tests and backup restoration exercises.

## Immediate repository priorities

Phase 1 now implements the server-resolved membership context, named permission foundation, private document endpoint, activation-required account provisioning, production secret validation, default-off AI SQL, audit writer and legacy Express production block. These controls require production migration/rehearsal and broader domain coverage before the platform is multi-tenant ready.

Phase 2A tenant-qualifies existing payroll, approvals, notification, aggregate/report-source, activity, resignation and job database operations. The isolated migration and read-only integrity validator pass. Per-tenant integration credentials/outbound destinations and durable scheduler locking remain mandatory deployment controls.

Phase 2A adds tenant-qualified financial/approval/notification/aggregation paths, explicit tenant job iteration and tenant-first indexes. Per-tenant integration secrets/recipients and durable scheduler locks remain required before horizontal multi-tenant production.

1. Prevent deployment of unauthenticated `server/`.
2. Remove/fail on default secrets and rotate unknown `.env` credentials.
3. Disable public document access and shared HikCentral passwords.
4. Add tenant context/data scoping and two-tenant tests.
5. Replace AI SQL execution with typed authorized tools.
6. Remove OTP/JWT/PII debug logging and correct unsupported privacy claims.
7. Add CSP/HSTS/Permissions-Policy, shared rate limiting, webhook verification, audit events and CI scanning.
