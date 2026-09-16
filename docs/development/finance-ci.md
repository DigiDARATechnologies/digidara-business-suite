# Finance Continuous Integration (CI)

This document describes the Continuous Integration (CI) pipeline for the DigiDARA Finance product.

## 1. What Finance CI does
The Finance CI workflow automates the validation of the Finance application code to ensure code quality and prevent regressions. It specifically checks:
- **Backend**: Installs dependencies, runs automated tests using the `npm test` command.
- **Frontend**: Installs dependencies, runs ESLint via `npm run lint`, and verifies the production build via `npm run build`.
- **Docker Validation**: Confirms that both the backend and frontend `Dockerfile`s can build successfully without errors.

## 2. When Finance CI runs
The Finance CI workflow is triggered automatically on GitHub Actions:
- On `push` to the `product/finance` branch.
- On `pull_request` targeting paths `products/finance/**` or the CI configuration file itself (`.github/workflows/finance-ci.yml`).
This ensures it only runs when relevant Finance product code changes, avoiding unnecessary runs for other products like CRM or People.

## 3. How to run the important CI checks locally
You can manually run the same checks the CI runs on your local machine:

**Backend Checks**:
```bash
cd products/finance/backend
npm ci
npm test
```

**Frontend Checks**:
```bash
cd products/finance/frontend
npm ci
npm run lint
npm run build
```

## 4. Finance Docker build command
To validate the Docker builds locally similar to how CI does it, you can run:

```bash
# Backend
cd products/finance/backend
docker build -t digidara-finance-backend:local .

# Frontend
cd products/finance/frontend
docker build -t digidara-finance-frontend:local .
```
Alternatively, you can build all services using docker compose:
```bash
cd products/finance
docker compose build
```

## 5. Required non-secret environment variables
During the CI run, the backend tests require some environment variables to execute properly without trying to read real credentials. The CI provides safe placeholder values:
- `JWT_SECRET`: A string of at least 32 characters (e.g., `ci_secret_that_is_at_least_32_characters_long_for_testing`)
- `DB_HOST`: `localhost`
- `DB_PORT`: `3306`
- `DB_USER`: `root`
- `DB_PASSWORD`: `rootpassword`
- `DB_NAME`: `digidara_finance`

## 6. Known CI limitations
- **Database Dependency in Tests**: While unit tests mostly stub the database, some integration tests inside `backend/tests/integration/` might fail in CI if they implicitly require a fully running MySQL instance. If a real database connection is needed, a MySQL service container may be required in the GitHub Actions workflow in the future.
- **Docker Compose Validation**: The current CI builds individual Dockerfiles to ensure build syntax and dependency correctness. It does not spin up the complete `docker-compose.yml` stack to run integration tests against the live containers.
