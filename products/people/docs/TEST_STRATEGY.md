# Test strategy

Run commands from `products/people/`. Python 3.12 and Node 22 match CI and Docker.

```sh
python -m venv .venv
python -m pip install -r backend/requirements.txt
python -m compileall -q backend
python -m pytest -q
npm ci
node --experimental-strip-types --test client/tests/session-client.test.mjs client/tests/phase-c-session.test.mjs client/tests/phase-d-chat-privacy.test.mjs client/tests/attendance-status-filter.test.mjs
npm run build
docker compose config --quiet
docker build -f backend/Dockerfile -t digidara-people-backend:test .
docker build -f Dockerfile.frontend -t digidara-people-frontend:test .
```

The backend suite covers unit, API, authorization, security, migrations, concurrency, runtime and tenancy. Tests using `PHASE_A_MYSQL_TEST_PORT` require their explicitly disposable database contract. External HTTP, SMTP, HikCentral and production access are forbidden or mocked.

CI runs the backend suite once with disposable MySQL 8.4, validates disposable Redis, uses deterministic `npm ci`, runs client session/privacy tests, builds the frontend, checks configuration safety and builds both images from the product root. Paths derive from the checkout or source file, never a local machine or container mount.
