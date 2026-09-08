# Backend

The Express application entry point is `src/server.js`; `src/app.js` composes middleware and feature routes. Runtime source lives under `src`, while migrations, operational scripts, tests, environment files, and package metadata stay at the backend root.

```bash
npm run dev
npm test
npm run migrate:status
npm run migrate:up
npm run migrate:down
```

Services are grouped into `ai`, `finance`, and `payments`. Controllers and routes use matching feature folders. Tests are separated into `tests/unit` and `tests/integration`.

Migrations are the schema source of truth. Backend startup validates that no migration is pending and never mutates schema automatically. See `../docs/DATABASE_MIGRATION_GUIDE.md` before migrating or rolling back a database.
