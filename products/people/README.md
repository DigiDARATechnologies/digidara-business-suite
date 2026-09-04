# DigiDARA People

DigiDARA People is an HRMS application being evolved into a secure, multi-tenant SaaS product. It includes employee self-service, attendance and check-in/out, leave, payroll, employee documents, notifications, resignations, dashboards, a workforce chatbot, and optional HikCentral attendance synchronization.

This guide is for a developer or operator joining the project for the first time. Docker is the recommended way to start the complete application.

## Current status

- Phase 1 SaaS and security foundations are implemented.
- Phase 2A tenant isolation is implemented for the converted HRMS domains.
- Phase 2B tenant-owned integrations and full production isolation are not implemented.
- Docker runs MySQL, Flask/Gunicorn, React/Nginx, and a dedicated HikCentral scheduler.
- The backend automated suite contains 38 tests.
- Existing migrations `001` and `002` are ordered migrations and must not be edited after deployment.

## Repository location

The application lives in `products/people` on branch `product/people`.

```text
digidara-business-suite/
├── products/
│   └── people/              # This application
│       ├── backend/         # Flask API, services, migrations, tests
│       ├── client/          # React and TypeScript frontend
│       ├── deploy/          # Nginx configuration
│       ├── docs/            # Architecture, security, and operations docs
│       ├── scripts/         # Validation and migration utilities
│       ├── compose.yaml     # Docker Compose services
│       └── README.md
└── ...other suite products
```

## Technology stack

| Area | Technology |
|---|---|
| Frontend | React 18, TypeScript, Vite, Nginx |
| Backend | Python 3.12, Flask, Gunicorn |
| Primary database | MySQL 8.4 |
| Attendance source | External HikCentral PostgreSQL |
| Scheduling | APScheduler in a dedicated container |
| AI provider | Groq-compatible service when explicitly configured |
| Deployment | Docker and Docker Compose v2 |

## Runtime architecture

```text
Browser -> localhost:8080 -> Nginx frontend
                              |
                              | /api/*
                              v
                         Flask/Gunicorn
                              |
                              v
                            MySQL

HikCentral PostgreSQL -> scheduler -> MySQL attendance data
```

Only the frontend port is published to the host. Backend port 5000 and MySQL port 3306 remain inside the Compose network.

## 1. Prerequisites

Install:

1. Git.
2. Docker Desktop on Windows/macOS, or Docker Engine on Linux.
3. Docker Compose v2 (included with current Docker Desktop).
4. At least 4 GB of free memory for Docker.
5. An unused local port 8080, or configure another `FRONTEND_PORT`.

Verify the tools:

```powershell
git --version
docker --version
docker compose version
docker info
```

If `docker info` cannot contact the engine, start Docker Desktop and wait for it to report that the engine is running. Do not change application code, authentication, or security settings to work around Docker Desktop, port, permission, or Windows filesystem problems.

## 2. Clone the correct branch

```powershell
git clone --branch product/people --single-branch https://github.com/DigiDARATechnologies/digidara-business-suite.git
Set-Location digidara-business-suite\products\people
```

Confirm the location:

```powershell
git branch --show-current
Get-Location
Get-ChildItem compose.yaml, .env.example, backend, client
```

The branch must be `product/people`, and the directory must end in `products\people`.

## 3. Create the local environment file

```powershell
Copy-Item .env.example .env
```

Open `.env` and replace every `replace-with-...` placeholder. Never commit `.env`.

Core variables:

| Variable | Purpose |
|---|---|
| `SECRET_KEY` | Flask secret; at least 32 random characters |
| `JWT_SECRET` | JWT signing secret; a different value of at least 32 characters |
| `DB_USER` | MySQL application user |
| `DB_PASSWORD` | MySQL application-user password |
| `DB_NAME` | MySQL database name |
| `MYSQL_ROOT_PASSWORD` | MySQL administrator password, different from `DB_PASSWORD` |
| `ADMIN_EMAIL` | Initial administrator login email |
| `ADMIN_PASSWORD` | Initial administrator password for a new database |
| `CORS_ORIGINS` | Allowed frontend origin, normally `http://localhost:8080` locally |

Generate independent secrets in PowerShell:

```powershell
[Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
[Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
```

Use one output for `SECRET_KEY` and the other for `JWT_SECRET`.

HikCentral variables:

| Variable | Purpose |
|---|---|
| `PG_HOST` | Reachable HikCentral PostgreSQL hostname/IP |
| `PG_PORT` | PostgreSQL port, normally 5432 |
| `PG_DB` | HikCentral database name |
| `PG_USER` | Read-capable HikCentral PostgreSQL user |
| `PG_PASS` | PostgreSQL password; use `PG_PASS`, not `PG_PASSWORD` |
| `APP_TIMEZONE` | Scheduler timezone, normally `Asia/Kolkata` |
| `HIKCENTRAL_SYNC_INTERVAL_MINUTES` | Automatic sync interval, normally 30 |

Do not use placeholder HikCentral credentials when real synchronization is expected.

## 4. Validate Compose configuration

```powershell
docker compose config --quiet
```

No output means validation passed. If a variable is missing, correct `.env` and retry. Avoid sharing output from `docker compose config` because resolved output can contain secrets.

## 5. Build images

```powershell
docker compose build
```

This builds the shared backend/scheduler Python image and the frontend Nginx image. A first build can take several minutes.

## 6. Initialize a new database

Start MySQL and wait for it to become healthy:

```powershell
docker compose up -d mysql
docker compose ps mysql
```

Initialize the base schema and apply pending migrations:

```powershell
docker compose run --rm backend python -c "from db import init_db; from migrations.runner import run_migrations; init_db(); run_migrations()"
```

Use this combined command for a new database. Applied versions are recorded in `schema_migrations`.

Do not edit migrations `001` or `002`. A future schema change requires a new numbered migration with review.

## 7. Start the application

With working HikCentral credentials and connectivity:

```powershell
docker compose up -d
```

Without HikCentral connectivity, start only the core application:

```powershell
docker compose up -d mysql backend frontend
```

This intentionally omits `scheduler`. Do not replace integration data or weaken business/security logic merely to make the scheduler start.

## 8. Verify the deployment

```powershell
docker compose ps
Invoke-RestMethod http://localhost:8080/api/health
Invoke-WebRequest http://localhost:8080/
```

Expected results:

- `mysql`, `backend`, and `frontend` are running and healthy.
- `scheduler` is running when started.
- `/api/health` succeeds.
- The frontend returns HTTP 200.

Open [http://localhost:8080](http://localhost:8080) and sign in with `ADMIN_EMAIL` and `ADMIN_PASSWORD` from `.env`.

## 9. Verify HikCentral automatic synchronization

The scheduler synchronizes shortly after startup and then every `HIKCENTRAL_SYNC_INTERVAL_MINUTES`.

```powershell
docker compose ps scheduler
docker compose logs --tail 100 scheduler
```

Real attendance appears only after:

1. The Docker host can reach HikCentral.
2. `PG_HOST`, `PG_PORT`, `PG_DB`, `PG_USER`, and `PG_PASS` are correct.
3. HikCentral contains source attendance records.
4. Source employee identifiers map to DigiDARA People employees.
5. The scheduler completes successfully.

Keep exactly one scheduler replica to avoid concurrent duplicate synchronization.

## 10. Validate data and run tests

```powershell
docker compose run --rm backend python /app/scripts/validate_tenant_data.py
docker compose run --rm backend pytest -q
```

The tenant validator should finish with `result=PASS` and zero failures. The test suite should report all 38 tests passing.

After React changes, verify the production frontend build:

```powershell
docker compose build frontend
```

## 11. AI chatbot configuration

The chatbot includes deterministic handlers for supported live workforce questions. Groq is a separate model provider used when an API key is available to the backend process.

`AI_SQL_ENABLED` controls AI-generated SQL; it is not the Groq on/off switch. Compose deliberately pins `AI_SQL_ENABLED=false`. Do not enable AI SQL without a security review, tenant-isolation tests, and explicit approval.

The current Compose file does not inject a Groq key. A Groq-enabled deployment needs an intentional, security-reviewed configuration for `GROQ_API_KEY`, `GROQ_MODEL`, and `GROQ_FALLBACK_MODEL`. Never store a real key in Git or `.env.example`.

## 12. Persistent data

| Volume | Contents |
|---|---|
| `mysql_data` | MySQL database |
| `private_documents` | Private employee documents |
| `profile_pictures` | Employee profile pictures |

Normal restarts and `docker compose down` retain these volumes.

The following command permanently removes local database records, documents, and profile pictures. Do not run it unless deletion is explicitly intended:

```powershell
docker compose down --volumes
```

Treat uploaded employee data as sensitive and protect its backups and retention lifecycle.

## 13. Daily development commands

```powershell
# Start stopped containers
docker compose start

# Inspect status and recent logs
docker compose ps
docker compose logs --tail 100 backend frontend mysql
docker compose logs --tail 100 scheduler

# Follow backend logs
docker compose logs --follow backend

# Rebuild after dependency or Dockerfile changes
docker compose build backend frontend
docker compose up -d --force-recreate backend frontend

# Apply pending migrations without reseeding
docker compose run --rm backend python -m migrations.runner

# Stop services but retain data
docker compose stop

# Remove containers but retain named volumes
docker compose down
```

## 14. Optional Vite development

For frontend hot reload:

```powershell
npm install
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). Vite proxies `/api` to `http://127.0.0.1:5000`, so a backend must be reachable on host port 5000. Standard Compose does not publish backend port 5000; use a deliberate local-development override rather than exposing it in production.

## 15. Safe Git workflow

From the monorepo root:

```powershell
git switch product/people
git pull --ff-only origin product/people
Set-Location products\people
```

Before committing:

```powershell
git status
git diff
docker compose run --rm backend pytest -q
```

Never commit:

- `.env` or environment-specific `.env.*` files
- API keys, tokens, passwords, certificates, or private keys
- SQL dumps or local databases
- `node_modules`, virtual environments, caches, logs, or build output
- Employee documents, profile pictures, or private uploads

Commit only related changes. Do not force-push shared branches.

## 16. Troubleshooting

### Docker engine is unavailable

Start/restart Docker Desktop, confirm Linux-container mode, and retry `docker info`. If the environment remains unavailable, record the exact failure and stop. Do not change security or application behavior as a workaround.

### Port 8080 is occupied

Set another port in `.env`, then recreate the frontend:

```dotenv
FRONTEND_PORT=8081
```

Open `http://localhost:8081`.

### A service is unhealthy

```powershell
docker compose ps
docker compose logs --tail 200 mysql
docker compose logs --tail 200 backend
docker compose logs --tail 200 frontend
```

Fix the reported configuration/connectivity issue. Do not bypass authentication, tenant isolation, CORS, or database validation.

### HikCentral data is not updating

```powershell
docker compose logs --tail 200 scheduler
```

Check VPN/network access, firewall rules, DNS, PostgreSQL port 5432, credentials, source records, and employee mapping. The password variable is `PG_PASS`.

### Profile pictures disappear after restart

```powershell
docker compose ps backend
docker volume ls
```

Confirm the `profile_pictures` volume exists and do not use `docker compose down --volumes`. Photos lost before persistent storage was configured must be uploaded again.

### A migration fails

Save the complete error and stop further migration attempts until the database state is reviewed. Do not edit already-applied migrations `001` or `002`.

## 17. Additional documentation

- [Docker setup](docs/DOCKER_SETUP.md)
- [Docker validation report](docs/DOCKER_VALIDATION_REPORT.md)
- [SaaS target architecture](docs/SAAS_TARGET_ARCHITECTURE.md)
- [Tenant isolation model](docs/TENANT_ISOLATION_MODEL.md)
- [RBAC permission matrix](docs/RBAC_PERMISSION_MATRIX.md)
- [Security baseline](docs/SECURITY_BASELINE.md)
- [Test strategy](docs/TEST_STRATEGY.md)
- [Phase 1 report](docs/PHASE1_IMPLEMENTATION_REPORT.md)
- [Phase 2A report](docs/PHASE2A_IMPLEMENTATION_REPORT.md)

## Current limitations

- Phase 2B tenant-owned integration configuration is not implemented.
- HikCentral, SMTP, WhatsApp, and related outbound settings remain operational/global where configured.
- The scheduler is single-replica and does not use distributed locking.
- Full production-like two-company end-to-end validation remains future work.
- AI-generated SQL stays disabled pending explicit security review.

## Newcomer checklist

- [ ] Clone branch `product/people`.
- [ ] Change directory to `products/people`.
- [ ] Install and start Docker.
- [ ] Copy `.env.example` to `.env` and replace all placeholders.
- [ ] Keep secrets and employee data outside Git.
- [ ] Run `docker compose config --quiet`.
- [ ] Build images.
- [ ] Initialize the database and apply migrations.
- [ ] Start core services and the optional scheduler.
- [ ] Verify containers and `/api/health`.
- [ ] Log in with the configured administrator account.
- [ ] Run the tenant validator and all backend tests.
- [ ] Review logs before starting feature work.
