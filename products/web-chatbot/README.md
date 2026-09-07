# Web chatbot

FastAPI backend and Next.js frontend, with MySQL managed through Docker Compose.

## Local Docker setup

Run from `products/web-chatbot/`:

```sh
cp .env.example .env
cp backend/.env.example backend/.env
```

Replace the placeholder passwords, JWT secret, and API keys in the local files.
Keep `DATABASE_URL_DOCKER` consistent with `MYSQL_PASSWORD` (URL-encode the password
in the URL). Compose overrides the backend's `DATABASE_URL` with this Docker URL.
Configure optional Meta/WhatsApp credentials only when using those integrations.

```sh
docker compose up --build
```

Frontend: http://localhost:3000. Backend health: http://localhost:8000/health.
The backend runs Alembic migrations on startup after MySQL becomes healthy.
For frontend development outside Docker, copy `frontend/.env.example` to
`frontend/.env.local` and configure the public values.

## Continuous integration

`.github/workflows/web-chatbot-ci.yml` runs on every push and pull request targeting
`product/web-chatbot`. It rejects tracked `.env` files, validates Dockerfiles and
Compose configuration, builds both images through Compose, and runs pytest inside
the backend image. Any build or test failure fails the job. No deployment or image
publishing is configured, and CI uses placeholder configuration without live API keys.

Documentation-only pushes also trigger CI, allowing a small README change to verify
the branch trigger without changing application behavior.

The imported project had no backend test suite. Initial offline smoke tests cover
the health endpoint, password verification, and text chunking. These do not validate
database migrations or external OpenAI/Meta integrations.

To run the same backend tests locally after building the image:

```sh
docker compose run --rm --no-deps backend sh -ec 'python -m pip install -r requirements-test.txt; python -m pytest -q'
```

Only `.env.example` files with placeholder values belong in Git. Local `.env`
variants are excluded from both Git and Docker build contexts.
