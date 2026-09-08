# Docker setup

This deployment runs Nginx/frontend, Gunicorn/backend, MySQL 8.4, Redis, and a dedicated durable scheduler. MySQL, Redis and Gunicorn are private; only Nginx is published.

## Prerequisites

- Docker Desktop configured for Linux containers
- Docker Compose v2
- Free host port 8080, or set `FRONTEND_PORT` to another port

## Configure secrets

Copy `.env.example` to `.env`, set unique production values, and keep `.env` uncommitted. `SECRET_KEY` and `JWT_SECRET` must each contain at least 32 characters. Database root and application passwords must differ. `ADMIN_PASSWORD` is used only when initializing a new database.

## Build and initialize

The backend entrypoint is the single Compose migration owner. It applies pending migrations before Gunicorn; backend readiness gates scheduler and frontend startup:

```powershell
docker compose config --quiet
docker compose build
docker compose up -d
docker compose ps
```

Migration 004 creates refresh-session revocation triggers. The Compose MySQL
service enables `log_bin_trust_function_creators` so the local schema owner can
create those triggers while binary logging is enabled. If the MySQL container
already exists after pulling this setting, recreate it first:

```powershell
docker compose up -d --force-recreate mysql
```

Production deployments should run migrations with a dedicated account that has
the required schema and trigger privileges.

Separately managed deployments must designate one migration owner before web or scheduler processes:

```powershell
docker compose run --rm backend python -m migrations.runner
```

## Validate

```powershell
docker compose run --rm backend python /app/scripts/validate_tenant_data.py
docker compose run --rm backend pytest -q
Invoke-RestMethod http://localhost:8080/api/health
Invoke-RestMethod http://localhost:8080/api/ready
Invoke-WebRequest http://localhost:8080/
docker compose logs --tail 100 backend frontend mysql redis scheduler
```

Uploaded private employee documents are stored in the `private_documents` volume, mounted only into the backend. MySQL uses `mysql_data`. Back up both named volumes according to the deployment environment's recovery policy.

## Operations

```powershell
docker compose stop
docker compose start
docker compose down
```

Do not use `docker compose down --volumes` unless permanent deletion of database and document data is intended.

The scheduler runs durable resignation, contained notification, and eligible HikCentral jobs. Provider execution remains fail-closed without valid tenant configuration and mappings. Verify it with:

```powershell
docker compose logs --tail 100 scheduler
```

Keep one scheduler replica. Redis counters are ephemeral; use a managed/HA Redis design when availability requirements demand it.
