# Docker Run Guide

The complete Docker architecture and troubleshooting guide is in [README-Docker.md](README-Docker.md).

This Docker setup does not require changes to the application source code.

## Services

- `frontend`: React/Vite production build served by Nginx on `http://localhost:5173`
- `backend`: Node/Express API on the private Compose network; Nginx proxies `/api` to it.
- `mysql`: MySQL 8 with a persistent Docker volume

## First Run

Copy the Docker env template:

```powershell
Copy-Item .env.example .env
```

Edit `.env` and replace `JWT_SECRET` with a private random value of at least 32 characters.

Build and start everything:

```powershell
docker compose up --build
```

The backend container runs database migrations before starting the API.

## Open The App

```text
http://localhost:5173
```

Frontend health endpoint:

```text
http://localhost:5173/healthz
```

## Stop Containers

```powershell
docker compose down
```

## Stop And Delete Docker Database Data

Only use this when you intentionally want to remove the Docker MySQL data:

```powershell
docker compose down -v
```

## Useful Commands

Run migrations manually:

```powershell
docker compose run --rm backend npm run migrate:up
```

View logs:

```powershell
docker compose logs -f backend
docker compose logs -f frontend
docker compose logs -f mysql
```
