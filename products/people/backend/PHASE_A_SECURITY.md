# Phase A security containment

Scope: N1, N2, N3, N4, N6, N7, N8 and related K2/K3 only. No production migration or deployment was performed.

## Deployment and compatibility

- Run `python -m migrations.runner` from the backend directory with the intended deployment configuration before enabling the updated reset endpoints. Migration `003_phase_a_reset_challenges` adds nullable `challenge_id`, durable `attempts`, and a unique challenge index. It invalidates legacy reset rows. Repeated execution is safe; rollback retains these additive columns and must not revive old codes. Do not run old and new reset handlers concurrently.
- Every previously issued access token must sign in again. New JWTs contain an HMAC of the current password hash; middleware compares it on every request. Password changes and resets invalidate old JWTs without a session-schema migration.
- Effective access requires an active tenant, membership, user, and linked employee. Membership roles are reread on every request. Demotion therefore applies to already-issued tokens. Revocation affects subsequent requests, not work already executing.
- Refresh tokens were only constrained to the authenticated account and made to issue the current membership/credential claims. The existing requirement for a valid access token on refresh remains; rotation, token families, hashing, and per-session logout revocation are deferred.
- Public signup returns 403 without writes. Administrators continue existing provisioning and activation flows. No SaaS invitation system was added.
- Employee removal now terminates employment and suspends access. Employee, user and historical HR/payroll records remain. Email and username uniqueness remain reserved; no erasure/reuse or rehire workflow was introduced. The active employee list excludes inactive records; tenant-authorized ID/history queries remain available.
- Profile uploads accept verified JPEG, PNG, and WebP, at most 5 MiB and 16 million pixels. Pillow re-encodes to metadata-free JPEG with server-generated names. Retrieval requires employee ownership or existing employee-read permission within the tenant. Existing stored images are decoded again; unsupported legacy files return 404. Removed/replaced files may remain on disk without an accessible database reference; storage cleanup is deferred.
- Frontend photos use authenticated fetch and temporary blob URLs. Self-service forms submit only permitted fields and display administrative fields read-only. Reset calls now include normalized account email and the server-issued challenge ID alongside the code.

## Authorization and reset behavior

Employee self-updates use a dedicated contact/personal/address/bank field allowlist. Administrative salary and employment fields require `employee.update`; role management additionally requires `tenant.settings.update`. Unknown or prohibited update fields are rejected before writes.

Broad route aliases were replaced with existing named permissions: payroll read/manage/finalize, employee read/create/update/delete, reports read, tenant settings update, and integrations manage. HR retains the permissions in the existing model and cannot perform payroll mutation, employee deletion, or administrator credential management. No payroll calculation or integration logic changed.

Reset codes use `secrets`, a random account-bound challenge ID, and keyed digest storage. Resend invalidates earlier challenges. Expiration is 15 minutes; five incorrect attempts exhaust a challenge. Account/challenge row locks and a conditional update allow only one final consumer. Successful reset updates the existing credential mirror, invalidates other challenges, deletes refresh tokens, and invalidates old access tokens. Unknown accounts and email-delivery failures receive the same generic response shape; no constant-time email-delivery guarantee is made.

## Rate limits and proxy configuration

One Flask-Limiter instance is initialized on the real app. Login: 10/minute per peer and 30/hour per normalized account. Forgot-password: 5/hour per peer and account. Verification and final reset: 10/minute per peer and 20/hour per account per endpoint. Activation resend: 5/hour per peer. Existing activation and contact limits remain attached.

`RATELIMIT_STORAGE_URI` defaults to `memory://`, so counters are per process, reset on restart, and are not shared across the two default Gunicorn workers. Challenge-attempt counters remain durable in MySQL. A supported shared storage backend and its driver must be provisioned separately for deployment-wide counters.

Forwarded headers are ignored by default. `TRUSTED_PROXY_CIDRS` may list only controlled proxy peers which overwrite `X-Real-IP`; arbitrary `X-Forwarded-For` chains are never trusted. Unconfigured proxies share a peer limit and may throttle legitimate clients together. Compose was not changed to provision these options; an operator must pass them through an appropriate deployment override. Do not trust an entire network containing untrusted clients.

## Regression execution

`tests/security/test_phase_a.py` exercises the real Flask middleware/routes and real MySQL transactions. Set `PHASE_A_MYSQL_TEST_PORT` only to a fresh disposable MySQL 8.4 instance with database `people_phase_a_test`, root password `phase-a-disposable-only`, and a loopback listener. The fixture clears this fixed database. Never target an existing server. The suite otherwise skips these integration cases.

Run from the People directory: `python -m pytest -q -p no:cacheprovider`. Unit cases also cover proxy spoofing, credential-version invalidation, and image normalization. Existing tenancy, authorization, chatbot, and migration tests remain included. Tests replace email delivery and external I/O; they do not send real email or use production databases.

People CI now provides this disposable MySQL service only in the application-validation job so these regression cases execute rather than skip. Paths and other product workflows remain unchanged. No CI runtime/deployment architecture was introduced.

Deferred: refresh-token architecture, scheduler, schema/driver/credential/payroll consolidation, chatbot restoration, geofence, half-day leave, integration ownership, external AI privacy, broad logging/audit cleanup, report semantics, and documentation-count drift. Existing frontend dependency advisories and bundle-size warnings are outside this containment scope.
