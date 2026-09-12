# Phase A implementation and validation report

## Results

N1, N2, N3, N4, N6, N7, N8 and K2/K3 are implemented. See `PHASE_A_SECURITY.md` for deployment order, authorization details, compatibility changes, limitations, and deferred findings.

- Full backend: **121 passed**, 3 `datetime.utcnow()` deprecation warnings, 260.48 seconds. Includes 70 new security cases and 51 existing cases. No skipped integration tests in this run.
- Python compileall for backend application/modules/tests: passed. Application import: passed.
- Frontend `npm ci`: passed (297 packages; existing audit output reported 7 advisories: 2 low, 1 moderate, 4 high). No dependency upgrades outside the required Pillow addition.
- Frontend `npm run build`: passed, including the final image build. Existing Browserslist, output-directory and large-chunk warnings remain. No lint/test scripts are defined in package.json.
- Backend Docker image `digidara-people-backend:phase-a`: built successfully, including Pillow on Python 3.12 Linux.
- Linux-container security smoke/regression run: **70 passed**, 3 existing deprecation warnings, 189.01 seconds, using the built backend image and disposable MySQL network namespace. This exercises real Flask HTTP handlers through its test client; it is not a browser or full deployed-stack test.
- Frontend Docker image `digidara-people-frontend:phase-a`: built successfully, using Node 22 and Nginx.
- Compose configuration: passed with explicit test-only placeholders; no production secrets or deployment services were used.
- CI: only the People application test job gained a disposable MySQL service and test-port environment variable. Remote Actions was not run because nothing was pushed.

## Security regression matrix

Actual results below are executed HTTP/SQL assertions, not source-string checks.

| Scenario | Expected | Actual |
| --- | --- | --- |
| Anonymous public signup | No enrollment or user writes | 403; user count unchanged |
| Employee self salary update | Reject, preserve salary | 403 for salary and aliases; salary unchanged |
| Employee self normal profile update | Permit allowed contact field | 200; phone persisted |
| Employee employment/status/role update | Reject privileged fields | 403; status unchanged |
| HR admin payroll mutation | Deny generation/edit/finalization | 403 across mutation routes |
| Company admin payroll mutation | Permit scoped action | 200; generation, salary edit and paid state verified |
| Employee tenant-wide attendance access | Deny | 403 |
| Employee tenant-wide activity/assignment | Deny | 403; company admin succeeds |
| Foreign tenant employee update | Hide target and deny write | 404 |
| Foreign tenant payroll mutation | Hide target | 404 |
| Active user and membership | Permit authenticated access | 200 |
| Suspended user access | Deny existing token | 403 |
| Inactive membership access | Deny existing token | 403 |
| Role demotion | Remove privilege on next request | Same token changes from 200 to 403 |
| Credential revocation | Deny existing token | 403 |
| Anonymous profile-picture access | Deny | 401 |
| Foreign-tenant profile-picture access/upload | Hide target | 404 |
| Authorized profile-picture retrieval | Safe private image | 200 JPEG; no-store; valid decoded image |
| Active-content upload | Reject HTML/SVG/fake images | 400; no stored reference |
| Oversized image | Reject above 5 MiB | 413 |
| Appended active content in image | Remove through re-encoding | Removed for JPEG, PNG and WebP |
| Employee deletion/history preservation | Deactivate and retain history | 200; attendance/payment/payroll/leave/resignation rows retained; audit written; active list excludes worker; historical ID query succeeds |
| Old activation link after offboarding | Deny restoration | 400 |
| Admin provisioning and activation | Existing flow works once | 201 creation; 200 activation/login; reuse 400 |
| Password-reset wrong OTP | Deny | 400 |
| Password-reset brute-force attempts | Exhaust challenge at five failures | Correct code also rejected after five failures |
| Password-reset expiration | Deny expired challenge | 400 |
| Password-reset resend | Invalidate old challenge | Old 400; new 200 |
| Password-reset account binding | Deny another account's challenge | 400 |
| Password-reset reuse | Consume once | First 200; reuse 400 |
| Concurrent password-reset consumption | Exactly one success | One 200 and one 400 |
| Unknown account and mail failure | Same generic response | Both 200 with matching message/shape |
| Password reset/change session invalidation | Reject old access JWT | 401 |
| Auth limiter enforcement | Real app returns 429 | 11th login/minute and 6th forgot/hour return 429 |
| Forwarded-header spoofing | Ignore untrusted headers | Unit checks pass; explicit trusted peer uses validated X-Real-IP |
| Migration rerun/legacy challenges | Idempotent; legacy code unusable | Repeated migration succeeds; legacy row marked used |

## Changed files

All paths below are relative to the monorepo root.

| Area | Files |
| --- | --- |
| App and access enforcement | `products/people/backend/app.py`, `middleware/auth.py`, `session_security.py`, `rate_limits.py` (the latter three under the same backend directory) |
| Auth/reset | `products/people/backend/routes/auth.py`, `services/password_reset.py`, `migrations/versions/003_phase_a_reset_challenges.py` (services/migrations under backend) |
| Employee/profile protection | `products/people/backend/routes/employees.py`, `products/people/backend/services/profile_images.py`, `products/people/backend/requirements.txt` |
| Existing route permissions | Under `products/people/backend/routes/`: `activity.py`, `admin_payroll.py`, `attendance.py`, `checkin.py`, `notifications.py`, `payroll.py`, `resignation.py`, `settings.py`, `sync.py`, `whatsapp.py` |
| Regression tests | Under `products/people/backend/tests/`: `conftest.py`, `tenancy/test_tenant_context.py`, `security/test_phase_a.py`, `security/test_phase_a_unit.py` |
| Authenticated photo rendering | Under `products/people/client/src/components/`: `AuthenticatedImage.tsx`, `ProfileDropdown.tsx`, `layout.tsx` |
| Affected forms | Under `products/people/client/src/pages/`: `employee/profile.tsx`, `forgot-password.tsx`, `settings.tsx`, `signup.tsx` |
| CI | `.github/workflows/people-ci.yml` |
| Review/deployment notes | `products/people/backend/PHASE_A_SECURITY.md`, `products/people/backend/PHASE_A_VALIDATION.md` |

No CRM or sibling-product changes. No production database or email delivery was used. Added credentials are explicit disposable test placeholders, not production secrets. Work remains uncommitted on `product/people`; no push, merge, or PR was performed.
