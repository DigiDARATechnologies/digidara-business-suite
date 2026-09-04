# Legacy Express Backend Decision

`server/` is an obsolete parallel Express/MySQL implementation. Repository frontend calls target `/api` and the broad working HR API exists in Flask under `backend/`; no frontend import or deployment configuration was found that requires Express. Its employee/check-in routes are unauthenticated, use permissive CORS, and assume an incompatible employee schema.

Decision: retain source temporarily for comparison, but disable its production `npm start` command with an explicit failure. The supported production backend is Flask. `npm run dev` remains available only for controlled legacy investigation and must not be deployed or internet-exposed.

Before eventual deletion, confirm production process manifests and traffic logs outside this repository. Required behavior must be migrated to Flask; do not add a second tenant/auth implementation to Express.
