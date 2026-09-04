# DigiDARA People DPDP-Oriented Product Implementation

## Scope and disclaimer

This document specifies technical capabilities supporting privacy operations under India's Digital Personal Data Protection framework. It is not legal advice and does not establish compliance by itself. Counsel/data-governance owners must define lawful purposes, notices, retention, exemptions, processor contracts, cross-border/provider rules, grievance timelines and erasure exceptions.

## Current-state gaps

The repository has a static privacy page but no versioned notice, consent ledger, data-principal request workflow, export/erasure orchestration, retention rules, legal holds, private export artifacts, or privacy audit. HR documents are publicly retrievable by filename, sensitive fields are plaintext, and public lead data/OTP records have no expiry policy. The privacy page includes security/compliance claims not evidenced by the code; review them immediately.

## Data roles and inventory

Before implementation, record DigiDARA/tenant controller-processor responsibilities per processing purpose. Build a machine-readable inventory mapping each field/table/file/log/AI payload to tenant, data principal, purpose, sensitivity, source, recipient/provider, residency, retention class, exportability, erasure/anonymization rule and legal hold.

Initial high-risk categories: identity/contact/address, bank and tax data, salary/payroll, government documents, GPS/attendance, leave/reason data, performance data when added, credentials/security events, resignation records, public sales leads, support data, and AI prompts/results.

## Notice and consent model

Add:

- `privacy_notice_versions`: scope/locale, version, content hash/location, effective/published/retired timestamps.
- `processing_purposes`: stable purpose code, mandatory/optional, data categories and retention link.
- `consent_records`: tenant (when applicable), user/data-principal identity, purpose, notice version, granted flag, granted/withdrawn timestamps, source, evidence metadata and request ID.

Mandatory service/privacy acknowledgement must be stored separately from optional marketing consent. Consent withdrawal is as easy as grant, affects only dependent optional processing, and never silently rewrites historical evidence. On notice change, the server calculates whether renewed acknowledgement is required.

## Data Principal request workflow

Add `data_principal_requests` with opaque public reference, tenant, verified requester/user/employee, type (`DATA_EXPORT`, `ERASURE`, `GRIEVANCE`), state (`SUBMITTED`, `UNDER_REVIEW`, `APPROVED`, `REJECTED`, `COMPLETED`), scope, due date, assignee, decision reason, legal hold/retention exceptions, timestamps and audit correlation.

Transitions are centralized, permissioned, idempotent and audited. Identity verification uses the existing authenticated account plus step-up for sensitive delivery; unauthenticated recovery follows a separately approved workflow. Tenant admins can process their tenant only; platform staff require explicit support authorization.

## Personal data export

1. Resolve requester and tenant from the authenticated membership.
2. Take a consistent snapshot or versioned extraction through tenant-aware repositories.
3. Include only the requester’s personal data and intelligible provenance/purpose metadata defined by policy.
4. Exclude password/refresh/reset hashes, secrets, internal detection logic, other employees’ data, confidential admin notes unless legally required, and unrestricted audit/security data.
5. Generate an encrypted/private artifact asynchronously with checksum, expiry, attempt limits and audit event.
6. Deliver via step-up authenticated, short-lived authorization; automatically delete on expiry while retaining minimal request evidence per policy.

Export tests must use two tenants and colliding/guessed IDs, and inspect the artifact contents—not only HTTP status.

## Erasure/anonymization

Erasure is a reviewed workflow, not cascading `DELETE employees`.

- lock/approve the request and calculate a data map plus retention/legal-hold decisions;
- invalidate sessions and integrations as appropriate;
- delete optional/profile/marketing/support data with no retention basis;
- remove private files and search/vector/AI derivatives;
- anonymize identifiers in records retained for payroll, statutory, fraud/security or other approved purposes;
- propagate deletion to backups/providers according to documented schedules/capabilities;
- verify completion and append a non-sensitive audit receipt.

The current `ON DELETE CASCADE` relationships must be reviewed before any erasure endpoint is enabled because they can delete attendance/payroll evidence indiscriminately.

## Retention and legal holds

Create tenant/default `retention_policies` by data class: employee profile, payroll/financial, attendance/GPS, leave, documents, audit, exports, leads, support, integration logs, AI conversations/tool executions and backups. Each policy has jurisdiction/version, trigger, duration, action, approval source, and exception behavior.

Scheduled enforcement is tenant-scoped, dry-run capable, idempotent, metered and audited. A legal hold overrides deletion and is itself permissioned/audited. Financial/legal defaults require counsel approval; code must not guess durations.

## Privacy by design controls

- purpose- and role-based field selection; do not expose `SELECT *` employee payloads;
- tenant isolation and private files as prerequisite controls;
- data minimization on forms, logs, analytics, AI prompts and third-party integrations;
- encryption/key management and masked administrative views;
- provider inventory/DPA/configuration for Groq, WhatsApp, SMTP, HikCentral and future object storage/payment systems;
- configurable tenant privacy contacts and grievance handling;
- auditable corrections, access, export, withdrawal, erasure and breach response;
- non-production data is synthetic or irreversibly de-identified.

## Verification and operational evidence

Tests cover notice version acceptance, optional consent withdrawal, tenant separation, request transition permissions, duplicate/idempotent submissions, export field allow-list/artifact expiry, erasure retention exceptions, session invalidation, file/provider cleanup, legal holds and audit masking. Operations maintain processing records, request SLA dashboards, failed deletion queues, retention reports, restore/deletion reconciliation and incident evidence.

## Implementation order

1. Data inventory, ownership/legal decisions, and privacy-page correction.
2. Tenant isolation, private files, audit, session revocation and field minimization.
3. Versioned notices/purposes/consent.
4. Request workflow and private export.
5. Reviewed erasure/anonymization with legal holds.
6. Retention scheduler/provider propagation and operational dashboards.

No feature should be marketed as “DPDP compliant” solely because these tables or workflows exist.
