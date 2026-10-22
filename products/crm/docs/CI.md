# DigiDARA AI Powered CRM — Continuous Integration

## 1. What runs, and when

Workflow file: `.github/workflows/crm-ci.yml`.

Triggers:

- Push to the `product/crm` branch, when the change touches `products/crm/**` or the
  workflow file itself.
- Pull requests that touch `products/crm/**` or the workflow file itself.
- Manual runs via "Run workflow" in the GitHub Actions UI.

Unrelated product changes (e.g. `products/whatsapp/**`) do not trigger this workflow.

Three jobs run:

1. **backend** — installs `backend/requirements.txt`, runs a static syntax check, then runs
   the full backend test suite (`backend/tests/`).
2. **frontend** — installs frontend dependencies and runs the production build
   (`npm run build`). Also prints a non-blocking `npm audit` report.
3. **docker** — builds the backend, frontend, and WhatsApp-bot Docker images and runs a
   basic boot/health smoke test against the backend and frontend images. Runs only after
   `backend` and `frontend` succeed.

## 2. Running the same checks locally

### Backend

```powershell
cd products/crm/backend
pip install -r requirements.txt
python -m compileall -q .
$env:SECRET_KEY = "local-test-secret"
$env:JWT_SECRET_KEY = "local-test-jwt-secret"
python -m unittest discover -s tests -p "test_*.py" -v
```

The test suite does not need MySQL — every test file sets `DATABASE_URL=sqlite:///:memory:`
itself before importing the app, so the full suite (79 tests as of this writing) runs against
an in-memory SQLite database.

### Frontend

```powershell
cd products/crm/frontend
npm ci
npm run build
```

### Docker images

```powershell
cd products/crm
docker build --target prod -t digidara-crm-backend:local ./backend
docker build --target prod -t digidara-crm-frontend:local ./frontend
docker build -f Dockerfile.bot -t digidara-crm-bot:local .
```

Building these images does not require any production secret — the backend/frontend images
only need application code and dependencies to build; secrets are supplied at container
**run** time, not build time.

To run the full stack (mysql + backend + frontend + bot) as in production, use
`docker-compose.yml` with a real `.env` file, per `docs/DATABASE.md` / `docs/REQUIREMENTS.md`.

## 3. Non-secret environment variables used by CI

| Variable | Used for |
| --- | --- |
| `SECRET_KEY`, `JWT_SECRET_KEY` | Required by `backend/config.py` at app startup (`required_env`). CI uses fixed placeholder values — never real secrets — since the backend refuses to boot without them. |
| `DATABASE_URL` | Set by each test file to `sqlite:///:memory:`; the Docker smoke test sets it to a throwaway file path (`sqlite:////tmp/ci_smoke.db`) inside the container. |

No WhatsApp, Groq, SMTP, or Google credentials are configured in CI. Code paths that call these
external services degrade gracefully when unconfigured (see `services/*.py`), which is exactly
what the existing test suite already relies on.

## 4. Known CI limitations

- **No lint/static-analysis tool is configured in the project** (no ESLint config for the
  frontend, no Flake8/Ruff config for the backend). CI does not fabricate one. The backend job
  runs `python -m compileall` (catches syntax errors only, not style/quality issues) and the
  frontend `npm run build` step catches JS/JSX syntax and import errors via Vite's build.
- **No MySQL/Redis service is started in CI.** The backend test suite is fully self-contained
  against SQLite in-memory, so no service container is needed for tests. This means CI does
  not validate behavior that is genuinely specific to MySQL (e.g. schema-only SQL, collation).
  `backend/tests/test_schema_contract.py` covers model/`schema.sql` drift separately, without a
  live database.
- **The Docker backend smoke test overrides the image's normal `gunicorn` startup** and runs
  `python app.py` (single process) against a throwaway SQLite file instead. This is
  intentional: the built image's default multi-worker `gunicorn` command targets a real MySQL
  database in every actual deployment (see `docker-compose.yml`), and multiple Gunicorn workers
  racing to initialize the *same* SQLite file at once is a startup-only artifact of that
  combination that does not occur in production. The smoke test still boots the real image and
  confirms `/api/health` responds.
- **The WhatsApp bot image (`Dockerfile.bot`) is built but not smoke-tested** — it needs a
  MySQL database and WhatsApp/OpenAI credentials to do anything meaningful at runtime, which is
  out of scope for a build-validation smoke check.
- **`npm audit` is reported, not enforced.** Fixing the pre-existing frontend dependency
  vulnerabilities is a separate task from CI setup and could involve breaking dependency
  upgrades; CI surfaces the report without blocking merges on it.
