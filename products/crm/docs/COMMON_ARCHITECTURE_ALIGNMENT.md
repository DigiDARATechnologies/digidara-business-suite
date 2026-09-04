# Architecture

DigiDARA CRM is a full-stack CRM with a Flask REST API and React/Vite frontend.

## Backend

- `backend/app.py` creates the Flask app, initializes extensions, registers route blueprints, and performs startup synchronization.
- `backend/models/` contains SQLAlchemy ORM models.
- `backend/routes/` contains REST API blueprints.
- `backend/services/` contains external integration logic for AI, email, WhatsApp, and Google Reviews.
- `backend/permissions.py` defines RBAC pages, actions, role aliases, and default permissions.
- `backend/schema.sql` is the MySQL Workbench schema and seed script.

## Frontend

- `frontend/src/App.jsx` defines authenticated routes.
- `frontend/src/context/AuthContext.jsx` stores JWT auth state and user permissions.
- `frontend/src/components/Layout/` contains the application shell, sidebar, and topbar.
- `frontend/src/components/UI/` contains reusable UI primitives.
- `frontend/src/pages/` contains module screens.
- `frontend/src/api/client.js` configures Axios and auth headers.

## Security Model

- Authentication uses JWT access and refresh tokens.
- Backend access is guarded by `permission_required(page, action)`.
- Frontend navigation uses the same permission keys returned from `/auth/me`.
- Staff users are scoped to assigned records in modules such as leads, customers, and tasks.

## Current Limitations

- No formal migration framework yet — schema changes are additive SQL statements in `backend/schema.sql` plus a handful of standalone files in `backend/migrations/`, not a versioned migration tool.
- Integration secrets are stored in configuration/database fields and should be hardened before production.
- API responses are not yet standardized across all modules.
- CRM is single-tenant today. See [`COMMON_ARCHITECTURE_ALIGNMENT.md`](COMMON_ARCHITECTURE_ALIGNMENT.md) for the full data-ownership analysis, single-tenant assumptions, and the prepared entry points for future tenant/SaaS context.

## Testing, CI, and Docker

- Automated backend test suite: `backend/tests/` (unittest), run via `python -m unittest discover -s tests`. See [`TESTING_GUIDE.md`](TESTING_GUIDE.md) for the manual QA checklist and [`CI.md`](CI.md) for what the automated suite covers and how to run it locally.
- CI: `.github/workflows/crm-ci.yml` runs the backend test suite, a frontend production build, and Docker image builds with boot/health smoke tests on every push/PR touching `products/crm/**`.
- Docker: `backend/Dockerfile` and `frontend/Dockerfile` each define `dev` and `prod` build targets; `docker-compose.yml` (prod) plus `docker-compose.override.yml` (dev) select between them. See [`CI.md`](CI.md) for build commands.
