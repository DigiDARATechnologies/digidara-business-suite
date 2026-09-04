# Test Strategy

## Local setup

From the repository root on Windows PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
```

The repository uses `pytest.ini`, with suites under `backend/tests/api`, `authorization`, `migrations`, `security`, and `tenancy`.

## Phase 1 release blockers

- TenantContext must ignore browser tenant IDs and validate membership/tenant status.
- Tenant A admin cannot list/search/get/update/delete Tenant B employee or guessed sequential IDs.
- Tenant A employee cannot access Tenant B employee/self-service data.
- Document routes must use tenant filters, randomized private keys, authentication and `no-store` downloads.
- Shared default passwords and default-on LLM SQL are prohibited.
- Migration contains the legacy tenant, memberships, audit, activation and tenant backfills.

Mocked API tests exercise Flask route behavior without requiring production data. Before production rollout, run the same scenarios against an isolated MySQL database populated by the real migration. Set up a dedicated database/user and never point destructive tests at a database whose name is not explicitly approved as a test database.

## Validation commands

```powershell
.\.venv\Scripts\python.exe -m compileall -q backend
Set-Location backend
..\.venv\Scripts\python.exe -c "import app; print('backend import ok')"
```

Frontend has no lint script. Build with the repository's configured Node/npm environment using `npm run build`. Missing dependency installation is repaired with the lockfile/package manifest, never by changing Vite configuration for a sandbox.

## Next test additions

Phase 2A adds domain source/regression gates and a real isolated MySQL migration/idempotency rehearsal plus read-only integrity validation. The current backend total is 25 passing tests.

Add real MySQL migration forward/idempotency tests, document streaming tests with temporary storage, activation-token consumption tests, all remaining HR-domain two-tenant tests, refresh rotation tests, and browser end-to-end smoke flows.
