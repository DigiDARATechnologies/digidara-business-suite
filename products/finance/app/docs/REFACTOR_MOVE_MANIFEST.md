# Refactor move manifest

Status: completed on 2026-08-11.

This is the filesystem rollback map because Git is unavailable. Reverse each listed move to restore the original layout; the deleted entries were classified as regenerable or unreachable before removal.

## Backend

- Application source: `backend/{app.js,server.js,config,controllers,middleware,models,routes,services,utils}` → `backend/src/`
- AI core services → `backend/src/services/ai/core/`
- AI module services → `backend/src/services/ai/modules/`
- AI chatbot services → `backend/src/services/ai/chatbot/`
- AI report service → `backend/src/services/ai/reports/`
- Finance services → `backend/src/services/finance/`
- Payment service → `backend/src/services/payments/`
- Tests → `backend/tests/unit/` and `backend/tests/integration/`

## Frontend

- App shell/routes → `frontend/src/app/`
- Layout components → `frontend/src/components/layout/`
- Generic components → `frontend/src/components/common/`
- Feature pages/components/services → matching `frontend/src/features/<feature>/` folders
- Shared HTTP client remains `frontend/src/services/api.js`

## Deletions approved by audit

- `frontend/dist/`
- `dev-server.log`
- `dev-server-error.log`
- `tmp/pdfs/inspect_gia_zip.py`
- `frontend/src/components/AIInsights/NextBestActionCard.jsx`

All listed moves and deletions were completed. Application behavior, route URL strings, API contracts, database models, migrations, environment variables, calculations, and visual styles were not intentionally changed.
