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

Nginx sends `/api/` to the backend. Backend workers never start the scheduler. The backend startup script applies ordered migrations through `011` before Gunicorn; the scheduler independently requires current schema readiness.

## Prerequisites

The supported first-time setup uses Docker Compose. Install Git and a current Docker Desktop or Docker Engine with the Compose plugin. Allocate enough Docker memory for the frontend build, MySQL, Redis, the API, and the scheduler. Python and Node are needed only when running development checks directly on the host.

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

On PowerShell, copy the environment file with `Copy-Item .env.example .env`. Generate independent high-entropy values for `SECRET_KEY` and `JWT_SECRET`; do not reuse either value as a database or administrator password.

Open <http://localhost:8080> and sign in with `ADMIN_EMAIL` and `ADMIN_PASSWORD` from `.env`. Change the bootstrap administrator password after the first successful sign-in.

Production requires unique `SECRET_KEY` and `JWT_SECRET` values of at least 32 characters, MySQL credentials, explicit `CORS_ORIGINS`, `APP_TIMEZONE`, `TRUSTED_PROXY_CIDRS`, one trusted proxy hop, and shared Redis `RATELIMIT_STORAGE_URI`. Initial administrator values are required for a fresh Compose deployment. SMTP and external providers are optional and do not gate readiness.

Separately managed deployments run `python -m migrations.runner` from `backend/` once before application processes. Do not run concurrent migration owners or edit applied migrations.

## Health and operation

```sh
curl http://localhost:8080/api/health
curl http://localhost:8080/api/ready
docker compose logs --tail 100 backend scheduler mysql redis frontend
```

`/api/health` is process liveness. `/api/ready` requires MySQL and the latest migration. Keep one scheduler replica. Back up MySQL and private document/profile volumes before releases or migrations; rehearse environment-specific restore procedures.

If startup fails, run `docker compose ps` first, then inspect the logs above. Configuration errors usually identify a missing `.env` value; readiness failures usually indicate that MySQL is unavailable or migrations did not finish. After changing configuration, recreate affected services with `docker compose up -d --build`. Use `docker compose down` to stop the stack. Do not add `--volumes` unless you intend to erase the local database and uploaded-file volumes.

## Development and validation

```sh
python -m venv .venv
python -m pip install -r backend/requirements.txt
python -m compileall -q backend
python -m pytest -q
npm ci
node --experimental-strip-types --test client/tests/session-client.test.mjs client/tests/phase-c-session.test.mjs client/tests/phase-d-chat-privacy.test.mjs
npm run build
docker build -f backend/Dockerfile -t digidara-people-backend:local .
docker build -f Dockerfile.frontend -t digidara-people-frontend:local .
```

Tests use mocks or explicitly disposable MySQL. Never point them at production or customer databases. CI uses Python 3.12, Node 22, MySQL 8.4, Redis, one backend suite, client tests, configuration checks, Compose validation, and both image builds.

## Security and integration boundaries

Tenant identity comes from authenticated membership, and RBAC protects administrative actions. Refresh tokens rotate with replay detection. Private files require authenticated tenant access. Generated SQL is disabled; deterministic HR handlers are tenant scoped and submitted chat history is not externally forwarded.

WhatsApp delivery remains fail-closed until a safe tenant-owned provider contract and verified destination exist. HikCentral requires tenant-owned configuration and explicit external-ID mappings; unmapped identities are skipped.

Payroll is the calculation authority and payments represent settlement/history. Fractional leave uses fixed precision. Attendance enforces one open session per tenant employee, bounded geofence accuracy, overnight checkout, and distinct-employee reporting.

## Documents

- [Stable Baseline V1](docs/STABLE_BASELINE_V1.md)
- [Release checklist](docs/STABLE_BASELINE_V1_RELEASE_CHECKLIST.md)
- [Docker operations](docs/DOCKER_SETUP.md)
- [H1 runtime hardening](docs/PHASE_H1_RUNTIME_HARDENING.md)
- Historical phase reports remain implementation evidence rather than current operating instructions.

Stable Baseline V1 is a controlled foundation. It does not claim production deployment, zero defects, unlimited scale, enabled outbound integrations, or completed future SaaS features.
