# DigiDARA People

DigiDARA People is an established HRMS being evolved into a secure multi-tenant SaaS platform. It combines a React/Vite frontend with a Flask backend and supports local container deployment through Nginx, Gunicorn, and MySQL.

## Current Status

- Existing HRMS functionality is implemented and operational in the established application environment.
- Phase 1 SaaS/security foundations are implemented: tenants and memberships, server-resolved tenant context, RBAC foundations, audit support, production secret validation, private document handling, and default-disabled AI SQL.
- Phase 2A tenant isolation is implemented for the currently converted HRMS domains, including tenant-qualified data paths and tenant-first indexes.
- Docker deployment files and static configuration/security checks are complete.
- Repository documentation records 25 passing backend tests.
- Phase 2B is **not implemented**. This is not yet unrestricted multi-company production-ready SaaS.

The checked-in Docker validation report records Docker Desktop as unavailable on its validation host. Container builds, runtime health, restored-data migration, browser flows, and external integration checks are therefore not claimed as validated here.

## Core Features

- Employee management and employee self-service
- Attendance, check-in/out, and HikCentral synchronization
- Leave requests and approvals
- Payroll and payments
- Performance and employee activity tracking
- Private employee documents
- Dashboards and analytics
- Notifications, announcements, and events
- Resignation workflows

## Technology Stack

| Area | Verified technologies |
|---|---|
| Frontend | React, TypeScript, Vite |
| Backend | Python, Flask, Gunicorn |
| Data | MySQL; PostgreSQL connectivity for HikCentral |
| Infrastructure | Docker, Docker Compose, Nginx |

## Architecture

```text
Browser
   |
   v
Nginx / Vite frontend (:8080 on host)
   |
   | /api/*
   v
Flask / Gunicorn backend (:5000, Docker network only)
   |
   v
MySQL 8.4 (:3306, Docker network only)

External: HikCentral PostgreSQL (not a Compose database)
```

Only `frontend` is published to the host. Nginx serves the SPA and proxies relative `/api` requests to `backend`; the backend and MySQL communicate over the private Compose network.

## Docker Architecture

1. `mysql` — MySQL 8.4, health checked, with persistent `mysql_data`.
2. `backend` — Flask served by Gunicorn as a non-root user. The backend-only `private_documents` volume stores private employee documents.
3. `frontend` — a multi-stage Node build served by Nginx, published on host port 8080 by default.

Migrations are deliberately separate from normal container startup.

## Prerequisites

Docker deployment requires Docker Desktop or Docker Engine configured for Linux containers, Docker Compose v2, and an available port 8080 (or a different `FRONTEND_PORT`). Git is needed only for repository operations. Non-Docker development additionally requires Python 3, Node.js/npm, and compatible MySQL.

## Environment Configuration

Create local configuration from the placeholder template:

```powershell
Copy-Item .env.example .env
```

**Never commit `.env`, other `*.env` files, credentials, tokens, SQL dumps, or private employee documents.** Replace all placeholders before use.

Important variable groups:

- Security: `APP_ENV`, `SECRET_KEY`, `JWT_SECRET`
- Initial administrator: `ADMIN_EMAIL`, `ADMIN_PASSWORD`
- MySQL: `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`, `MYSQL_ROOT_PASSWORD`
- Web/storage: `CORS_ORIGINS`, `FRONTEND_PORT`, `PRIVATE_DOCUMENT_ROOT`
- HikCentral PostgreSQL: `PG_HOST`, `PG_PORT`, `PG_DB`, `PG_USER`, `PG_PASS`
- SMTP: `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USE_TLS`, `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_DEFAULT_SENDER`
- External services: `WHATSAPP_TOKEN`, `PHONE_NUMBER_ID`, `VERIFY_TOKEN`, related WhatsApp template/recipient variables, `GROQ_API_KEY`, `GROQ_MODEL`, `GROQ_FALLBACK_MODEL`
- Controls: `AI_SQL_ENABLED`, `BYPASS_GEOFENCING`

The application expects **`PG_PASS`**, not `PG_PASSWORD`. Production `SECRET_KEY` and `JWT_SECRET` values must each be at least 32 characters. Keep `AI_SQL_ENABLED=false` unless explicitly security-reviewed.

## Quick Start with Docker

From the repository root, after preparing `.env`:

```powershell
docker compose config --quiet
docker compose build
docker compose up -d mysql
docker compose run --rm backend python -c "from db import init_db; from migrations.runner import run_migrations; init_db(); run_migrations()"
docker compose up -d
docker compose ps
```

Open [http://localhost:8080](http://localhost:8080). The combined initialization command is intended for a new database; migrations must remain an explicit operator step.

## Existing Database / Data Restoration

Compatible existing HRMS data may be restored into the Docker MySQL database before applying current migrations.

- Back up and verify the source database first.
- Never overwrite a production database during local restoration.
- Treat SQL dumps as sensitive and never commit them.
- Verify the target database before import, then run the migration runner.
- On Windows, `cmd /c` redirection can avoid PowerShell encoding changes with `mysqldump`; keep credentials out of command history.

Detailed operations belong in [Docker setup](docs/DOCKER_SETUP.md).

## Database Migrations

Migrations are ordered, explicit, and recorded in `schema_migrations`. Existing migration files should not be casually edited after use. After restoring an older compatible HRMS database, run:

```powershell
docker compose run --rm backend python -m migrations.runner
```

Migrations 001 and 002 implement the Phase 1 SaaS foundation and Phase 2A tenant-first indexes. The current Docker report does not verify execution against restored data.

## Tenant Isolation

Phase 1 introduced canonical tenants, tenant memberships, named permissions, audit events, and server-resolved `TenantContext`. Tenant identity is derived from a validated server-side membership, not a browser-supplied tenant ID.

Phase 2A tenant-qualifies converted employee, attendance, leave, payroll/payment, approval, document, notification, dashboard/aggregation, activity, resignation, and scheduled-processing paths. RBAC and object-level tenant predicates protect converted operations. External integration credentials and outbound destinations are not yet fully tenant-owned.

## Tenant Data Validation

The read-only validator checks for unowned tenant rows, orphan memberships, employee/child tenant mismatches, invalid company-profile ownership, and invalid document metadata:

```powershell
docker compose run --rm backend python /app/scripts/validate_tenant_data.py
```

It prints `result=PASS` only when its failure count is zero. The current Docker report records this container execution as unverified.

## Automated Tests

```powershell
docker compose run --rm backend pytest -q
```

Repository test documentation records **25 passing tests** across API, authorization, migration, security, and tenancy suites. Execution inside the current Docker validation remains unverified.

## HikCentral Integration

Attendance synchronization connects to external HikCentral PostgreSQL using `PG_HOST`, `PG_PORT`, `PG_DB`, `PG_USER`, and `PG_PASS`. The dedicated `scheduler` service syncs once at startup and every `HIKCENTRAL_SYNC_INTERVAL_MINUTES` (30 by default). Its credentials/mappings remain process-level and restricted to the legacy DigiDARA tenant model.

## Health Checks

```powershell
docker compose ps
Invoke-RestMethod http://localhost:8080/api/health
Invoke-WebRequest http://localhost:8080/
```

MySQL uses `mysqladmin ping`; the backend image checks `/api/health`; the frontend checks its Nginx root. Compose orders startup using MySQL and backend health.

## Security Notes

- Never commit `.env`, `*.env`, `*.sql`, private uploads, tokens, or credentials.
- Rotate accidentally exposed secrets immediately.
- Use strong, distinct secrets and least-privilege database accounts.
- Use secure production secret management and review CORS/dependency vulnerabilities before release.
- Keep private documents backend-only and protect their backups and retention lifecycle.
- Keep `AI_SQL_ENABLED=false` unless intentionally reviewed.

`.gitignore` protects `.env`, `*.env`, `*.sql`, `backend/private_uploads/`, and `private_uploads/`. `.dockerignore` excludes environment files and backend private uploads from build contexts.

## Docker Validation Status

| Validation | Current recorded result |
|---|---|
| Docker/Compose static configuration review | PASS |
| Docker Compose config | UNVERIFIED — Docker Desktop unavailable |
| Backend and frontend image builds | UNVERIFIED |
| MySQL, backend, and frontend health | UNVERIFIED |
| Legacy database restore and migration | UNVERIFIED |
| Browser login and HRMS module flows | UNVERIFIED |
| Tenant validator in Docker | UNVERIFIED |
| Backend tests | 25 passed outside current Docker validation; container run unverified |
| HikCentral connectivity/authentication/automatic synchronization | PASS — scheduler processed 2,113 source records on startup |
| Repeat-sync attendance count stability | UNVERIFIED |

The recorded blocker is an unavailable Docker Desktop engine pipe plus denied access to the local Docker client configuration. No application or security behavior was weakened as a workaround.

## Detailed Docker Documentation

- [Docker setup and operations](docs/DOCKER_SETUP.md)
- [Docker validation report](docs/DOCKER_VALIDATION_REPORT.md)

## Current Limitations

- HikCentral credentials and mappings are not fully tenant-owned.
- SMTP, WhatsApp, and notification destinations remain operational/global where configured.
- HikCentral automatic sync runs in a dedicated single-replica scheduler. Distributed locking and broader production monitoring remain future hardening work.
- Complete production-like two-company end-to-end validation is pending.
- Container builds, runtime health, restored-data migration, and external integration checks need rerunning when Docker Desktop is available.

## Roadmap

- **Phase 1 — implemented:** Existing HRMS plus SaaS/security foundations.
- **Phase 2A — implemented:** Tenant isolation for currently converted HRMS areas.
- **Phase 2B — planned:** Tenant-owned integrations and production operational isolation.
- **Future — planned:** Governed AI-native HRMS orchestration and later BusinessOS expansion.

Future roadmap items are not implemented product functionality.
