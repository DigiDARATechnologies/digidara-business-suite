# Phase B: authentication and session lifecycle

Starting checkpoint: `27f75cc8b6f89ef9e74e8f08482c7308bee19e21` on `product/people`, with a clean working tree. Phase A was retained, not reimplemented.

## Reconfirmed lifecycle and changes

Previously login inserted plaintext `refresh_tokens.token` values, returned them to a client which discarded them, and issued one-hour access JWTs. Both refresh and logout were behind access-token middleware. Refresh reused the same row until expiry; client code cleared access/user storage on 401 and logout never called the server. The global fetch interceptor and explicit fetch wrapper had separate expiry handling.

Now login issues a 15-minute access JWT plus a 384-bit random refresh token (`secrets.token_urlsafe(48)`). Only its SHA-256 digest is stored. Every login starts an independent family in the existing table. No parallel session table, device/IP tracking, cookie system, or credential consolidation was introduced.

`POST /api/refresh-token` accepts JSON `refresh_token` without requiring an access JWT. It resolves the digest, locks the owning user before the token, checks the current user/membership/tenant/employee and Phase A credential version, marks the old token rotated, and inserts a new token in one transaction. The family expires seven days after login, based on the database clock; refresh never extends that deadline. A failure rolls back the rotation. Responses contain replacement `token` and `refresh_token`; token-bearing responses are not cacheable.

The family ID is carried as the access JWT's `session_id`. Middleware still loads authoritative membership permissions and checks Phase A credential versions, and also requires a live unrevoked family. It never accepts tenant or role assertions from the client. A revoked family therefore loses access on subsequent requests, not merely at JWT expiry. Work already executing cannot be recalled.

Reusing a rotated/revoked token revokes all rows in that family and records reuse detection. Descendants cannot refresh or authorize API calls. Other independent login families remain usable. Concurrent refresh attempts have strict semantics: at most one rotation succeeds; the other detects reuse and revokes even the winner's descendant. There is no replay grace period.

## Logout and account events

- `POST /api/logout` uses the refresh credential, including a rotated ancestor, to revoke its family without an access token. Missing, malformed, unknown, and already-revoked credentials return the same idempotent success. Storage errors return a generic 503.
- `POST /api/logout-all` requires current authenticated access and revokes every family for that user. It has no account-management UI.
- `GET /api/session` validates the live session and returns current user/role data for client restoration, including accounts without a linked employee profile.
- Password change and credential reset revoke sessions in the existing transaction. Migration 004's user trigger covers all existing password writers, including employee and administrator password endpoints. The Phase A reset flow already atomically deletes every refresh record and changes the password hash; that behavior remains. No deleted family can have a usable descendant.
- Narrow triggers on user, membership, and employee updates revoke sessions on suspension/deactivation and binding changes. Reactivating the record does not reactivate an old family. Refresh independently validates effective state even if rows are stale. Tenant state remains independently checked on every refresh and protected API call.
- Demotion continues to use authoritative membership permissions immediately. Refresh reports the current role; stale role claims cannot restore privilege.
- Session logging emits fixed event names for refresh success/rejection, reuse, revocation, logout, and password-event revocation. New logging never includes access/refresh tokens, passwords, or reset codes.

## Migration and deployment

Apply `004_phase_b_refresh_sessions.py` after 003, using the existing migration runner. New fields are nullable `token_hash`, `family_id`, `membership_id`, `credential_version`, `rotated_at`, `revoked_at`, and `reuse_detected_at`, plus digest/family indexes. The legacy `token` column becomes nullable; legacy plaintext values are erased and those rows marked revoked. No plaintext backfill is performed and no rows/tables are dropped.

Three narrowly scoped triggers maintain session revocation for existing account-event writers: `people_session_user_revoke`, `people_session_membership_revoke`, and `people_session_employee_revoke`. The migration identity needs ALTER/INDEX/TRIGGER privileges and a valid persistent trigger definer with permission to update `refresh_tokens`. No runtime schema grants are required solely for rotation. Account updates fail transactionally if a required trigger cannot execute; do not silently disable these protections.

Deployment sequence:

1. Stop/drain old backend workers before migration. Do not run old plaintext-token code beside Phase B.
2. Back up according to the normal deployment process. Use the intended environment configuration; no deployment credentials are included here.
3. For an existing database, run `python -m migrations.runner` from `products/people/backend`. For a fresh database, run the existing schema initialization followed by the migration runner; schema-authority consolidation remains deferred.
4. Verify migration 004, its indexes, and all three triggers, then deploy matching backend and frontend artifacts.
5. Require every user to sign in again. Legacy refresh rows are unusable and old access JWTs lack a family claim.
6. Smoke-test login, protected access, refresh rotation, logout, and rejection after logout before reopening traffic.

The migration is rerunnable after partial DDL application and does not reactivate old rows. There is no automatic downgrade restoring plaintext sessions. Retain the additive fields/triggers during a reviewed rollback; returning to old code reintroduces the vulnerabilities and is not a safe compatibility strategy.

## Client decisions and limits

The existing browser-storage architecture is retained: access and refresh tokens use localStorage. This is **still exposed to same-origin XSS**; hashing at rest protects the database, not browser script access. Cookie auth was not partially introduced. Bearer/body credentials are explicitly supplied, rather than automatically attached authentication cookies; ordinary cross-site forms cannot authenticate refresh/logout without knowing the secret. Existing CORS remains unchanged. A future cookie migration must address Secure/HttpOnly/SameSite and CSRF together.

All API calls use one session-aware transport. Only `TOKEN_EXPIRED` triggers refresh, at most once; the original request is retried at most once. Ordinary permission failures do not trigger refresh. A promise coalesces in-tab refreshes; Web Locks additionally coordinate tabs where supported. A delayed expiry response notices already-replaced tokens. Logout captures the credential before waiting for any refresh, calls the server when possible, and clears all local credentials even offline. An in-flight refresh cannot repopulate storage after logout. Startup validates the session on the server before restoring identity.

Without Web Locks, simultaneous requests across separate tabs can trigger strict server reuse detection and require login. A lost refresh response is not retried because the old token may already be spent. Offline logout clears local state but cannot guarantee server revocation until the family expires or is otherwise revoked. These are explicit fail-closed/availability tradeoffs.

Phase A's shared limiter instance is retained: refresh 30/minute per effective peer; logout 120/minute; logout-all 30/minute. Default counters remain per-process memory, not shared across Gunicorn workers, and reset on restart. Trusted-proxy and shared-storage deployment considerations from Phase A remain unchanged. No rate-limit service was provisioned.

Rotated token digests are retained for reuse detection; no cleanup scheduler was added. Any future retention job must retain family history until the family's expiry. No browser/device management UI, refresh-cookie conversion, schema/driver/credential/payroll consolidation, scheduler/integration changes, chatbot changes, geofence/leave changes, or sibling-product changes were included.

## Validation entry points

Backend integration tests reuse the existing isolated MySQL fixture and `PHASE_A_MYSQL_TEST_PORT` variable so CI needs no new database architecture. The fixture only connects to loopback and the disposable `people_phase_a_test` database using test-only credentials. It truncates that fixed database; never point it at an existing server. External I/O and email are mocked.

- Full backend: `python -m pytest -q -p no:cacheprovider` from People with the isolated port configured.
- Phase B: `python -m pytest -q -p no:cacheprovider backend/tests/security/test_phase_b.py`.
- Client: `node --experimental-strip-types --test client/tests/session-client.test.mjs` on Node 22.
- Frontend: `npm ci`, `npm run build`. There are no package lint/test scripts; focused client tests use Node's existing test runner without added dependencies.

People CI gained only the focused client-test invocation. Its existing MySQL service and backend test discovery already exercise Phase B. No remote CI run or deployment was performed as part of this implementation.

## Final validation results

| Validation | Collected | Passed | Failed | Skipped | Result |
| --- | ---: | ---: | ---: | ---: | --- |
| Full backend on Windows with disposable MySQL | 148 | 148 | 0 | 0 | 359.37 seconds |
| Full backend in final Python 3.12 Linux image, fresh MySQL | 148 | 148 | 0 | 0 | 294.73 seconds |
| Phase B subset of each full run | 27 | 27 | 0 | 0 | Real HTTP handlers and MySQL transactions |
| Existing Phase A/security and other backend cases | 121 | 121 | 0 | 0 | All retained assertions pass |
| Focused Node client session tests | 9 | 9 | 0 | 0 | Includes concurrent expiry and logout/refresh race |
| Isolated Nginx/Gunicorn HTTP smoke | 9 checks | 9 | 0 | 0 | Login, expired access, refresh, access, logout and rejection |

Python compilation and Flask import passed without circular imports. `npm ci` installed 297 packages successfully; its existing audit output reported 7 advisories (2 low, 1 moderate, 4 high). The final frontend production build passed (3307 modules) with existing Browserslist/output-directory/chunk-size warnings. Backend and frontend Docker images built successfully as `digidara-people-backend:phase-b` and `digidara-people-frontend:phase-b`. Compose configuration passed with explicit disposable placeholders. No package dependencies changed.

Fresh bootstrap plus migrations 001–004 succeeded in both the regression database and separate runtime smoke database. Migration 003 regression assertions remain intact; 004 reruns safely and scrubs legacy plaintext. The final Linux run includes the final database-clock expiry and trigger definitions. The runtime smoke used the built Nginx and two-worker Gunicorn images on an internal-only network, with no published application ports or external integrations. This is real HTTP runtime coverage, not a visual browser UI test.

## Security regression matrix

Test names below refer to `backend/tests/security/test_phase_b.py`, except client rows which refer to `client/tests/session-client.test.mjs`.

| Scenario | Expected | Actual | Test |
| --- | --- | --- | --- |
| Login issues refresh credential | Random raw value returned only to client | 200; 64-character credential issued | `test_login_stores_only_digest` |
| Raw token absent from DB | Only digest stored | Legacy column NULL; digest differs; no raw value in row | `test_login_stores_only_digest` |
| Valid refresh without access JWT | Authenticate refresh credential | 200 even with invalid access header | `test_refresh_without_valid_access_rotates_and_preserves_expiry` |
| Refresh rotation | A → B → C, fixed family expiry | Three rows, two rotated, one current; unchanged expiry | `test_refresh_without_valid_access_rotates_and_preserves_expiry` |
| Old token replay | Reject and detect reuse | 401; reuse timestamp recorded | `test_replay_revokes_descendants_and_access_but_not_other_session` |
| Family revocation | Descendant access/refresh denied, other session retained | 401 for descendant; independent family refresh 200 | `test_replay_revokes_descendants_and_access_but_not_other_session` |
| Expired refresh | Deny | 401 | `test_inactive_sessions_cannot_refresh` |
| Revoked refresh | Deny | 401 | `test_inactive_sessions_cannot_refresh` |
| Inactive account | Deny | 401; reactivation cannot revive family | `test_inactive_sessions_cannot_refresh`, `test_reactivated_account_cannot_restore_revoked_family` |
| Inactive membership | Deny | 401; reactivation cannot revive family | `test_inactive_sessions_cannot_refresh`, `test_membership_reactivation_does_not_restore_old_session` |
| Employee deactivation | Deny refresh | 401 after normal offboarding | `test_employee_offboarding_revokes_session` |
| Demoted role | No stale privilege from refreshed JWT | Refresh 200; admin action 403 | `test_demotion_uses_authoritative_permissions_on_refresh` |
| Password change | All sessions revoked; new login works | Both change endpoints invalidate refresh/access; new login 200 | `test_password_change_revokes_every_session` |
| Administrator credential/password reset | Revoke affected user's sessions | No unrevoked rows; access/refresh 401 | `test_administrator_password_events_revoke_sessions` |
| Password reset | All sessions invalidated; new login works | Old access/refresh 401; new login 200 | `test_reset_revokes_every_session` |
| Logout | Revoke current family without access JWT | 200; access/refresh 401; other family remains usable | `test_logout_idempotent_and_scoped` |
| Repeated logout | Idempotent generic response | 200 for repeated/missing credential | `test_logout_idempotent_and_scoped` |
| Logout all | Revoke only current user | Both own families denied; foreign user's family works | `test_logout_all_revokes_only_current_user` |
| Concurrent refresh | At most one rotation; replay revokes family | One 200, one 401; no usable descendant | `test_concurrent_refresh_has_one_winner_then_family_is_revoked` |
| Refresh/logout concurrency | No surviving family | Logout 200; any descendant denied | `test_refresh_racing_logout_cannot_leave_a_usable_family` |
| Rotation failure | No partial rotation | Transaction rollback; original can still refresh | `test_refresh_rollback_leaves_no_partial_rotation` |
| Failed refresh client behavior | Clear credentials and require login | All three storage keys cleared; redirect asserted | `failed refresh clears every credential and requires login` |
| Access-token retry | Refresh once and preserve request | One rotation, two API sends, original POST body retained | `expired access rotates once and retries the original method/body` |
| Concurrent client failures | Single in-flight refresh | One rotation for two requests | `concurrent expired requests share one rotation` |
| Retry still rejected | No refresh loop | One rotation and one retry only | `retry rejection does not recurse into another refresh` |
| Offline/logout race | Always clear locally; still call server when possible | In-flight refresh cannot restore credentials; logout call asserted | `logout sends refresh credential and clears locally even when offline`, `an in-flight refresh cannot restore credentials after logout` |
| Foreign/invalid session | Generic denial | 401 for misbound membership, unknown/malformed credential | `test_foreign_membership_and_invalid_credentials` |
| Legacy credentials | Force new login | Raw column scrubbed; old refresh and access denied | `test_migration_scrubs_legacy_and_is_idempotent`, `test_legacy_access_token_requires_login` |
| Rate limit and logging | Attached limiter, no logged secrets | 31st refresh/minute 429; log assertions pass | `test_refresh_rate_limit_and_safe_logs` |
| External fetch | Never inject session credential | Unmodified external request | `external requests never receive browser session credentials` |

## Files and change control

Sixteen files changed: ten tracked files modified and six new files. At final review, `git diff --stat` for tracked changes reports **10 files changed, 269 insertions, 211 deletions**; new files are listed separately because normal Git diff omits untracked files.

Modified:

- `.github/workflows/people-ci.yml` — invoke client session regressions.
- `products/people/backend/routes/auth.py` — issue/refresh/logout/logout-all/session endpoints and revocation logging.
- `products/people/backend/middleware/auth.py` — family validation, refresh/logout exemptions, existing password-event logging.
- `products/people/backend/session_security.py` — token digests, issuance, rotation, family checks/revocation, fixed security events; Phase A credential-version function retained.
- `products/people/backend/tests/security/test_phase_a.py` — helper creates a real stored family for its access JWT; existing security assertions retained.
- `products/people/backend/tests/tenancy/test_tenant_context.py` — family-aware fixture for existing middleware tests.
- `products/people/client/src/hooks/use-auth.tsx` — store both credentials, validate restoration, server logout.
- `products/people/client/src/lib/fetch-with-auth.ts` — delegate to shared session transport while retaining JSON/timeout behavior.
- `products/people/client/src/main.tsx` — global fetch uses the same transport.
- `products/people/client/src/pages/activate-account.tsx` — terminate/clear the previous session before switching login identity.

New:

- `products/people/backend/migrations/versions/004_phase_b_refresh_sessions.py`.
- `products/people/backend/tests/security/test_phase_b.py`.
- `products/people/backend/tests/security/runtime_phase_b_smoke.py`.
- `products/people/client/src/lib/session-client.ts`.
- `products/people/client/tests/session-client.test.mjs`.
- `products/people/docs/PHASE_B_SESSIONS.md`.

Final review included `git diff`, `git diff --stat`, `git diff --check`, and a scope/secret-marker check. No CRM/sibling product, tracked `.env`, production secret, or production data was introduced. Test credentials are explicitly disposable. No real SMTP, HikCentral, WhatsApp, or Groq connection was used. HEAD remains the Phase A checkpoint. Nothing was committed, pushed, merged, opened as a PR, or deployed; the changes await review.
