# CRM internal-launch changes — 8 October 2026

Scope: password recovery, email ownership verification, staff invitations,
backup/restore/rollback verification, failure alerts, support access and policy
drafts. Commercial billing and plan quotas are excluded.

## Account flows

Password-reset links expire after 30 minutes; verification after 24 hours;
invitations after 48 hours. Tokens are random, stored only as hashes, bound to
the user/tenant/email address, consumed once and carried in the URL fragment.
Reset completion revokes existing sessions. Request responses do not reveal
whether an email exists. Rate limits apply. New email signup sessions cannot
access workspace data before verification. Existing accounts are not locked out.
Invitations remain inactive until accepted and can be resent from Employees.

Platform SMTP uses CRM_ACCOUNT_SMTP_* so it cannot accidentally change a
workspace's own Gmail integration. The authorised sender/support mailbox is
`digidaratechnologies@gmail.com`, reused server-side from Finance. Credentials
must never be committed. SMTP authentication was checked without sending a
message to a third-party recipient.

## Database and rollout

Back up the full database, documents, backend/frontend and .env; retain images.
Stop CRM writers. Apply only `backend/migrations/20261008_account_lifecycle.sql`
(not the destructive full schema file). Deploy the rebuilt backend/workers and
frontend, verify public health, and retain the previous images for rollback.
The added columns/table are backward compatible with the previous backend.

Public signup is paused for the internal rollout until Terms and Privacy Policy
are reviewed and published. Existing workspaces and staff invitations remain
usable. `/support` exposes the authorised mailbox; `/terms` and `/privacy` explain
that publication is pending. Drafts are in this directory and are not approved
public policies.

## Operations

`ops/crm_ops.py backup` writes private checksummed database and document archives
with row-count/document-hash manifests under `/opt/crm-test/ops-backups`.
`drill --backup PATH --image IMAGE` restores into a disposable MySQL/container
network with no external access and compares records/documents/backend health.
It never restores over production. The previous backend image can be selected
to rehearse rollback. Sandbox containers/network/files are cleaned up.

`health` checks public API, core containers, disk space and backup freshness.
Failures email CRM_ALERT_EMAIL (defaulting to the platform SMTP user), with a
one-hour notification throttle. `--dry-run-alert` verifies the failure path
without sending mail. Cron runs health every five minutes and backup every six
hours. Backup retention is not automatically purged; approve a retention policy
before public launch. Off-server replication is not configured by this change.

## Existing test failures

The date-filter fixture now uses a fixed UTC time away from the IST boundary.
Custom-field tests use distinct phone numbers so duplicate prevention stays
intact. Manual generation tests explicitly enable follow-ups; safety checks
remain. WhatsApp settings tests expect the now-public business-account ID.
Fresh-install schema declarations now include customer/task custom fields.

Validation: the full suite passed all 397 tests after triage and account changes.
Additional image-level cases cover signup state and invitation lifecycle.
A database/document canary restore and previous-image rollback drill both passed
with one document's bytes/hash verified and no external network access.
