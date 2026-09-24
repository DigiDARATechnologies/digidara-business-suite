# DigiDARA People

DigiDARA People is the Business Suite HR application. It provides tenant-scoped employee, leave, payroll, attendance, document, resignation, reporting, and deterministic HR assistant workflows. This directory is the complete product boundary.

## Runtime

| Service | Purpose |
|---|---|
| `frontend` | React/Vite served by Nginx; the only published service |
| `backend` | Python 3.12, Flask and two-worker Gunicorn API |
| `mysql` | MySQL 8.4 application and durable-job data |
| `redis` | Shared production rate-limit counters |
| `scheduler` | One dedicated APScheduler process using the durable F1 ledger |

Nginx sends `/api/` to the backend. Backend workers never start the scheduler. Before Gunicorn, the backend startup script applies ordered migrations through `011` and provisions the configured administrator only when the user table is empty; the scheduler independently requires current schema readiness.

## Prerequisites

The supported first-time setup uses Docker Compose. Install Git and a current Docker Desktop or Docker Engine with the Compose plugin. Keep port `8080` free, or set `FRONTEND_PORT` in `.env`. Allocate at least 4 GB of Docker memory for the frontend build, MySQL, Redis, the API, and the scheduler. Python 3.12 and Node 22 are needed only when running development checks directly on the host.

Verify the required tools before continuing:

```sh
git --version
docker --version
docker compose version
docker info
```

## Quick start

Run commands from `products/people/`. Copy `.env.example` to `.env`, then replace the secret, database, and initial administrator placeholders. SMTP and HikCentral values may remain unset when those integrations are not enabled. Never commit `.env`, credentials, private uploads, database backups, private keys, caches, or build output.

```sh
cd products/people
cp .env.example .env
docker compose config --quiet
docker compose build
docker compose up -d
docker compose ps
```

If HikCentral is configured in `.env`, run the automatic employee and attendance setup immediately after the stack starts:

```powershell
docker compose run --rm backend python /app/scripts/setup_hikcentral.py
```

On PowerShell, copy the environment file with `Copy-Item .env.example .env`. Generate independent high-entropy values for `SECRET_KEY` and `JWT_SECRET`; do not reuse either value as a database or administrator password.

Open <http://localhost:8080> and sign in with `ADMIN_EMAIL` and `ADMIN_PASSWORD` from `.env`. Change the bootstrap administrator password after the first successful sign-in.

The `.env` administrator values create the first account only when the `users` table is empty. They never reset an existing account. Use the existing password or the normal password-reset flow when reusing a MySQL volume.

Confirm that every service is running and both API probes succeed:

```sh
docker compose ps
curl --fail http://localhost:8080/api/health
curl --fail http://localhost:8080/api/ready
```

The expected result is `healthy` for MySQL, Redis, backend, scheduler, and frontend; health returns `ok` and readiness returns `ready`. On PowerShell, `Invoke-RestMethod http://localhost:8080/api/health` and `/api/ready` provide the same checks.

Production requires unique `SECRET_KEY` and `JWT_SECRET` values of at least 32 characters, MySQL credentials, explicit `CORS_ORIGINS`, `APP_TIMEZONE`, `TRUSTED_PROXY_CIDRS`, one trusted proxy hop, and shared Redis `RATELIMIT_STORAGE_URI`. Initial administrator values are required for a fresh Compose deployment. SMTP and external providers are optional and do not gate readiness.

Separately managed deployments run `python -m migrations.runner` from `backend/` once before application processes. Do not run concurrent migration owners or edit applied migrations.

## Dataset and migrations

The repository does not ship a demo employee dataset or a production-data dump. A fresh database receives the schema, default `digidara` tenant, and configured bootstrap administrator. Create disposable employee and workflow data through the application after login; this exercises the same validation, tenant, credential, and audit paths used in normal operation.

Compose stores application data in the `mysql_data` volume and private files in `private_documents` and `profile_pictures`. Normal rebuilds and `docker compose down` preserve them. Before upgrading an existing database, take an environment-approved MySQL and private-volume backup, record the current image/revision, and run the read-only tenant audit:

```sh
docker compose run --rm backend python /app/scripts/validate_tenant_data.py
docker compose run --rm backend python -m migrations.runner
docker compose up -d
curl --fail http://localhost:8080/api/ready
```

The migration runner applies ordered versions once and records them in `schema_migrations`. The current baseline ends at `012_phase1_people_completion`. Migration 012 creates tenant-owned Departments and backfills non-empty legacy employee department text into tenant-local department records, retaining the text column for compatibility while `department_id` is authoritative for new assignments. It also adds Draft/Published announcements and tenant-owned company policies. Running migrations again is safe. Never edit a migration that has been applied, manually insert migration-ledger rows, or point validation commands at a production database unintentionally.

Migration 011 intentionally stops when an employee has multiple open self-service check-ins. Review and back up those rows before correcting them; retain the authoritative open session and preserve the disposition of every superseded row. The migration will resume normally after the conflict is removed. See [MySQL migration rehearsal](docs/MYSQL_MIGRATION_REHEARSAL.md) for the disposable fresh/upgrade procedure.

## First application flow

Use these short journeys to verify a new local installation:

1. Open `/admin/login` and sign in as the bootstrap administrator.
2. Open **Employees → Employee Management** and create a synthetic employee.
3. If SMTP is configured, use the activation email to set the employee password. If delivery fails, the employee remains created and the Credentials page can issue a replacement activation.
4. Open `/employee/login` in a private browser window and sign in as that employee.
5. Verify employee Profile, Attendance, Leave, Payroll, and Documents access.
6. Return as administrator and verify Attendance Summary, Approvals, Salary Paid History, Resignations, and the deterministic Admin AI assistant.

Employee creation and notification delivery are separate results: an SMTP failure must not roll back a successfully committed employee. Empty payroll, leave, attendance, and resignation screens are expected on a new database.

## Health and operation

```sh
curl http://localhost:8080/api/health
curl http://localhost:8080/api/ready
docker compose logs --tail 100 backend scheduler mysql redis frontend
```

`/api/health` is process liveness. `/api/ready` requires MySQL and the latest migration. Keep one scheduler replica. Back up MySQL and private document/profile volumes before releases or migrations; rehearse environment-specific restore procedures.

If startup fails, run `docker compose ps` first, then inspect the logs above. Configuration errors usually identify a missing `.env` value; readiness failures usually indicate that MySQL is unavailable or migrations did not finish. After changing configuration, recreate affected services with `docker compose up -d --build`. Use `docker compose down` to stop the stack. Do not add `--volumes` unless you intend to erase the local database and uploaded-file volumes.

| Symptom | Check | Action |
|---|---|---|
| Port 8080 is refused | `docker compose ps -a` | Start Docker, then run `docker compose up -d` |
| Page loads but login says invalid server response | `docker compose logs --tail 100 backend` | Restore backend readiness; the frontend alone cannot serve `/api` |
| Existing admin rejects the `.env` password | Reused MySQL volume | Use the established password or password-reset flow |
| Migration 011 requests operator review | Conflicting open `employee_checkins` | Back up the database and review the conflicting sessions; do not delete or invent history |
| Scheduler runs but imports zero HikCentral rows | Integration logs and mappings | Verify provider settings and explicit employee mappings |

## Optional HikCentral attendance

HikCentral is not required for the application to start. To enable it safely:

### Run automatic setup

After creating `.env` and starting the Compose stack, run this from `products/people/`:

```powershell
docker compose run --rm backend python /app/scripts/setup_hikcentral.py
```

This command automatically creates HikCentral employee profiles, email usernames, login accounts, activation tokens, and attendance. It does not ask for mappings while `HIKCENTRAL_AUTO_PROVISION=true`.

1. Set `PG_HOST`, `PG_PORT`, `PG_DB`, `PG_USER`, and `PG_PASS` in `.env` to a read-only HikCentral PostgreSQL account.
2. Set `LEGACY_INTEGRATION_OWNER_SLUG` to the one tenant that owns this legacy source; the default is `digidara`.
3. Recreate backend and scheduler with `docker compose up -d --build backend scheduler`.
4. As a company administrator, use the tenant integration API to verify the HikCentral integration is enabled and `READY`.
5. Keep `HIKCENTRAL_AUTO_PROVISION=true` and set `HIKCENTRAL_EMAIL_DOMAIN=company.com`. The sync uses the provider name, creates the local employee and activation-required account, and assigns `<employee_id>@company.com`; existing explicit mappings are always preserved.
6. Ensure `MAIL_SERVER`, `MAIL_USERNAME`, and `MAIL_PASSWORD` are configured so activation email can be delivered. Set `ACCOUNT_ACTIVATION_URL` to a URL reachable by employees when the server is not local.
7. Run `docker compose run --rm backend python /app/scripts/setup_hikcentral.py` for an immediate first sync, or wait for the scheduler. No mapping prompt is required in automatic mode.
8. The employee opens the newest activation email, creates a password, and signs in at `/employee/login` with the generated email address.
9. Inspect the sync summary and confirm the employee in **Employees → Employee Management** and attendance in **Attendance → Attendance Summary**.

A successful summary reports `processed`, `duplicates`, `skipped_unmapped`, `skipped_invalid`, and `failed`. Existing swipes may be counted as duplicates. Unmapped or invalid records are skipped without creating attendance for a guessed employee.

For a guided first-time setup, run the operator script from the repository root after copying `.env`:

```powershell
docker compose run --rm backend python /app/scripts/setup_hikcentral.py
```

The script validates `PG_HOST`, `PG_USER`, `PG_PASS`, and `PG_PORT`, tests the HikCentral PostgreSQL connection, creates or enables the approved legacy integration for `LEGACY_INTEGRATION_OWNER_SLUG`, and runs the first attendance sync. With `HIKCENTRAL_AUTO_PROVISION=true`, unmapped IDs create local employees named from HikCentral, use `<employee_id>@HIKCENTRAL_EMAIL_DOMAIN`, create activation-required login accounts, and send activation email after the database commit; no manual mapping is required. Set it to `false` to restore the reviewed mapping workflow. To inspect connectivity and mappings without changing data, use `--check-only`; explicit mappings can still be supplied with repeated `--map`, for example `--map 7=123 --map 8=124`.

HikCentral configuration and mappings are currently admin-API operations. This PowerShell example logs in without placing the password in command history, lists the tenant's integrations, creates one reviewed employee mapping, and starts a sync. Replace the example IDs only after comparing the HikCentral identity with the local employee record:

```powershell
$email = Read-Host "Company administrator email"
$securePassword = Read-Host "Company administrator password" -AsSecureString
$password = [Net.NetworkCredential]::new("", $securePassword).Password
$login = Invoke-RestMethod -Method Post -Uri http://localhost:8080/api/login `
  -ContentType application/json `
  -Body (@{ email = $email; password = $password; portal = "admin" } | ConvertTo-Json)
$headers = @{ Authorization = "Bearer $($login.token)" }
$integrations = Invoke-RestMethod -Headers $headers -Uri http://localhost:8080/api/integrations
$hikcentral = $integrations.data | Where-Object integration_type -eq "hikcentral"

$mapping = @{
  entity_type = "employee"
  external_id = "REVIEWED_HIKCENTRAL_EMPLOYEE_ID"
  local_entity_id = 123
  enabled = $true
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Headers $headers -ContentType application/json `
  -Uri "http://localhost:8080/api/integrations/$($hikcentral.id)/mappings" -Body $mapping
Invoke-RestMethod -Method Post -Headers $headers -Uri http://localhost:8080/api/sync/hikcentral
```

Repeat only the mapping request for each reviewed identity. Confirm imported data in **Attendance → Attendance Summary** and **Detailed Attendance**, then check `docker compose logs --tail 100 scheduler`. Clear `$password`, `$login`, and `$headers` from the PowerShell session when finished.

## Admin chatbot and optional Groq

The authenticated chatbot keeps a fixed routing order: tenant-scoped live-data intents, local workflow guidance, optional Groq conversation, then a local safe fallback. Employee, attendance, leave, payroll, workforce, and resignation results use fixed parameterized queries with the tenant and permissions established by the backend. Those results are never sent to Groq. The browser sends only the current message, and the backend ignores submitted chat history. AI-generated SQL remains disabled.

Live-data questions include payroll summaries and employee lists by payroll or paid-settlement state, approved leave overlapping a requested date or month, unique employees with resignation events, and first check-ins after a requested time. For an “every day” late-arrival question, the operational meaning is every day on which that employee has a recorded check-in in the requested period. Data wording such as “Who took leave this month?” stays in the deterministic path; procedural wording such as “How do I approve leave?” stays in local workflow guidance.

Company-policy questions such as “What is our leave policy?” use only active, tenant-owned policy records and never send policy content to Groq. If there is no matching active policy, the assistant says so rather than inventing one. General questions such as common policy best practices remain eligible for the optional general assistant. Company administrators and HR administrators can manage Departments, announcement drafts/publication, and policy drafts/publication; employees can read active departments, published announcements, and published policies.

Groq is optional. Without `GROQ_API_KEY`, live HR queries and workflow guidance continue to work and other questions receive the local fallback. To enable safe product/general conversation in Docker Compose, add these values to the untracked `products/people/.env` and recreate only the backend:

```dotenv
GROQ_API_KEY=replace-with-your-runtime-secret
GROQ_MODEL=openai/gpt-oss-120b
GROQ_FALLBACK_MODEL=openai/gpt-oss-20b
```

```powershell
docker compose up -d --build --force-recreate backend
```

Never commit a real key. Compose passes these variables only to the backend; the frontend, browser, and scheduler do not receive them. A provider error, timeout, rate limit, malformed response, or failed fallback model returns local guidance without exposing provider details.

## Development and validation

```sh
python -m venv .venv
python -m pip install -r backend/requirements.txt
python -m compileall -q backend
python -m pytest -q
npm ci
node --experimental-strip-types --test client/tests/session-client.test.mjs client/tests/phase-c-session.test.mjs client/tests/phase-d-chat-privacy.test.mjs client/tests/attendance-status-filter.test.mjs
npm run build
docker build -f backend/Dockerfile -t digidara-people-backend:local .
docker build -f Dockerfile.frontend -t digidara-people-frontend:local .
```

Tests use mocks or explicitly disposable MySQL. Never point them at production or customer databases. CI uses Python 3.12, Node 22, MySQL 8.4, Redis, one backend suite, client tests, configuration checks, Compose validation, and both image builds.

## Security and integration boundaries

Tenant identity comes from authenticated membership, and RBAC protects administrative actions. Refresh tokens rotate with replay detection. Private files require authenticated tenant access. Generated SQL is disabled; deterministic HR handlers are tenant scoped and submitted chat history is not externally forwarded.

WhatsApp delivery remains fail-closed until a safe tenant-owned provider contract and verified destination exist. HikCentral uses tenant-owned configuration; automatic provisioning is enabled by default for the configured email domain, while reviewed explicit mappings remain available and take precedence.

Payroll is the calculation authority and payments represent settlement/history. Fractional leave uses fixed precision. Attendance enforces one open session per tenant employee, bounded geofence accuracy, overnight checkout, and distinct-employee reporting.

## Documents

- [Stable Baseline V1](docs/STABLE_BASELINE_V1.md)
- [End-to-end validation](docs/STABLE_BASELINE_V1_E2E_VALIDATION.md)
- [Release checklist](docs/STABLE_BASELINE_V1_RELEASE_CHECKLIST.md)
- [Docker operations](docs/DOCKER_SETUP.md)
- [H1 runtime hardening](docs/PHASE_H1_RUNTIME_HARDENING.md)
- Historical phase reports remain implementation evidence rather than current operating instructions.

Stable Baseline V1 is a controlled foundation. It does not claim production deployment, zero defects, unlimited scale, enabled outbound integrations, or completed future SaaS features.
