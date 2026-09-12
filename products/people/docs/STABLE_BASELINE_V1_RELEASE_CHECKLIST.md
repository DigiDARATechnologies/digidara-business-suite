# Stable Baseline V1 release checklist

This is an operator checklist for a future release. It contains no credentials and does not authorize deployment.

## Pre-deploy

- [ ] Confirm the reviewed revision and immutable image tags.
- [ ] Take and verify a restorable MySQL backup.
- [ ] Back up private document and profile-image storage.
- [ ] Review migrations through `011`; confirm one migration owner and required trigger privileges.
- [ ] Validate unique database, root, initial-admin, Flask and JWT/session secrets.
- [ ] Configure reachable shared Redis; decide persistence/HA policy.
- [ ] Configure exact CORS origins, one proxy hop, trusted proxy CIDRs and `APP_TIMEZONE`.
- [ ] Confirm SMTP settings or document that mail is unavailable.
- [ ] Review tenant integration credentials, approved references and F3 mappings.
- [ ] Confirm WhatsApp remains disabled unless its full safe provider contract is reviewed.
- [ ] Run production configuration validation without printing values.
- [ ] Confirm `.env`, backups, private uploads and keys are absent from images and Git.

## Deploy

- [ ] Build immutable backend and frontend images from `products/people/`.
- [ ] Start MySQL and Redis and wait for real health checks.
- [ ] Run migrations once and stop on any failure.
- [ ] Verify the migration ledger reports `011_phase_g2_attendance_integrity`.
- [ ] Start backend and verify `/api/health` then `/api/ready`.
- [ ] Start exactly one scheduler and inspect its readiness/start log.
- [ ] Start frontend/Nginx and verify SPA plus proxied API readiness.

## Post-deploy

- [ ] Smoke authentication, refresh rotation and logout.
- [ ] Verify a tenant cannot read another tenant's employee.
- [ ] Perform authorized employee, leave, payroll and attendance reads.
- [ ] Run a deterministic tenant-scoped chatbot query.
- [ ] Check scheduler durable run/attempt status.
- [ ] Confirm unmapped integrations skip records and contained outbound paths do not send.
- [ ] Check request IDs, response headers and safe error categories.
- [ ] Search runtime logs for credential, token, OTP and private-payload leakage.
- [ ] Monitor MySQL, Redis, backend readiness and scheduler restart behavior.

## Rollback

- [ ] Prefer rolling the application image back only when the migrated schema is backward compatible.
- [ ] Do not blindly downgrade or edit the schema migration ledger.
- [ ] Stop scheduler execution before restoring data.
- [ ] Follow the environment's tested MySQL and private-volume restore procedure.
- [ ] Restore to an isolated environment first and verify schema/readiness before traffic.
- [ ] Record the incident, revision, migration state and recovery evidence without secrets.
