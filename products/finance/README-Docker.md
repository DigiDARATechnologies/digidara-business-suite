# DigiDARA AI Finance Docker Guide

## Architecture

The Compose stack contains:

- `frontend`: React/Vite production build served by Nginx on `http://localhost:5173`.
- `backend`: the existing Node.js/Express API on the private Compose network at port `5050`.
- `mysql`: MySQL 8.4 with persistent storage.

Browser requests use the frontend origin. Nginx proxies `/api/*` to `backend:5050`, so the browser does not need a container-only hostname and the frontend bundle does not contain a private Docker address.

## Configure Environment

From the repository root:

```powershell
Copy-Item .env.example .env
```

Set the values in `.env` before starting. Required runtime values are `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `JWT_SECRET`, and `CORS_ORIGINS`. Docker always builds the frontend with the same-origin API path `/api`; this prevents an old local `VITE_API_BASE_URL` from bypassing the Nginx proxy.

Optional integrations and limits use the names documented in `.env.example`, including `GROQ_API_KEY`, `DEFAULT_ADMIN_USERNAME`, `DEFAULT_ADMIN_EMAIL`, and `DEFAULT_ADMIN_PASSWORD`.

Team invitation delivery requires `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, and `SMTP_FROM_EMAIL`. Set `FRONTEND_URL` to the public Finance origin when possible (for example, `https://finance.example.com`). If it is omitted, the backend derives the invitation origin from the first non-local entry in `CORS_ORIGINS`; production never falls back to localhost. The deployment preflight rejects missing SMTP settings so the application cannot silently mock-send production invitations.

Do not commit `.env`. AI and SMTP credentials are passed only to the backend container and are never compiled into the frontend.

## Build And Start

```powershell
docker compose build
docker compose up -d
docker compose ps
```

Open the application at `http://localhost:5173`. The backend health endpoint is `/health` inside the Docker network. The frontend health endpoint is `http://localhost:5173/healthz`.

## Stop, Restart, And Logs

```powershell
docker compose logs -f
docker compose restart
docker compose down
docker compose up -d --build
```

`docker compose down` preserves named volumes. Do not use `docker compose down -v` unless you intentionally want to delete the Docker MySQL and uploaded-document data.

## Database Migrations

The existing custom migration registry in `backend/src/config/migrations.js` remains the schema source of truth. On backend startup, Compose waits for MySQL to become healthy, then runs `npm run migrate:up`.

The migration runner records applied migrations in `SequelizeMeta`, runs only pending migrations, and does not use `sequelize.sync({ force: true })` or drop existing tables. The API then verifies that no migrations remain pending before it starts.

```powershell
docker compose run --rm backend npm run migrate:status
docker compose run --rm backend npm run migrate:up
```

`migrate:down` is intentionally a manual rollback operation. Back up the database before applying new production migrations.

## Persistent Volumes

- `mysql_data`: MySQL data at `/var/lib/mysql`.
- `backend_storage`: uploaded contract and expense documents at `/app/storage`.

These volumes survive normal container recreation and `docker compose down`.

## Health And Startup Ordering

- MySQL uses `mysqladmin ping` and must be healthy first.
- Backend health checks `/health`, including a Sequelize database authentication check.
- Frontend health checks `/healthz`.
- Frontend startup waits for the backend health condition.

The backend handles `SIGTERM` and `SIGINT` by stopping scheduled agents, closing the HTTP server, and closing the Sequelize connection.

## Scheduled Agents And Integrations

The existing payment, subscription, student-fee, and contract agents remain in the backend process. No additional worker or scheduler container is added. Groq, SMTP, PDF, export, and upload code remain available with Docker-compatible configuration and persistent storage.

## Troubleshooting

```powershell
docker compose ps
docker compose logs --tail=200 mysql
docker compose logs --tail=200 backend
docker compose logs --tail=200 frontend
```

If Compose reports a missing required variable, check `.env`. If the backend is unhealthy, verify MySQL credentials and inspect migration output. If the browser loads but API calls fail, verify that Nginx is running and that the backend is healthy; frontend API requests should use `/api`, not `localhost`.

## Production Notes

Use a strong unique `DB_PASSWORD` and `JWT_SECRET`, provide real SMTP/Groq values only through a secret manager or protected environment, terminate HTTPS in a trusted reverse proxy, restrict `CORS_ORIGINS` to the real frontend origin, and back up both MySQL and uploaded-document volumes.
