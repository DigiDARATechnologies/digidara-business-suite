# Live tenant isolation fix

The live HTTPS two-workspace test confirmed shared role visibility, permissions,
role deletion/reassignment, customer-to-foreign-user name disclosure, and
customer-to-foreign-lead interest disclosure on commit f47c3030.

Roles, permissions, management endpoints, authentication payloads and AI role
validation now use tenant ownership. New email/Google signup provisions system
roles in its transaction. Same custom role keys can exist independently.
Customer mutations reject foreign lead and user references before applying any
changes. List serialization filters linked leads and suppresses names from
corrupt foreign assignments. AI customer mutations use the same validation.

## Deployment

Back up the CRM database and backend; retain the previous Docker image. Stop web,
bot, follow-up and campaign services during the role backfill. If role tables lack
tenant columns, apply `backend/migrations/20260925_tenant_roles_permissions.sql`.
Already scoped databases must skip that one-time DDL migration. Run
`python backfill_tenant_roles.py` using the new code and CRM environment. Existing
tenant definitions and permissions are preserved; missing custom-role definitions
are copied from legacy definitions only for existing assignments/configuration.
Start the rebuilt services, verify health, and rerun the disposable two-tenant
HTTPS test. No UI changes are needed. Rollback uses the previous image/backend and,
if needed, the backed-up role tables while all CRM writers are stopped.

## Validation before rollout

- 43 initial focused isolation checks passed.
- 98 expanded focused tests passed, including role ownership/deletion,
  customer reference rejection, defensive serialization, signup, backfill
  idempotency, employee deletion, AI actions and report scoping.
- Full backend run: 385 tests, 7 existing failures. The unchanged deployed
  commit reproduces the same 7 failures in the relevant 71-test subset:
  follow-up generation expectations, lead date filtering, missing schema
  custom-field declarations for tasks/customers, duplicate-phone fixture,
  and two WhatsApp settings response expectations. No new failures identified.
- Tests ran against isolated SQLite in a network-disabled container, not the
  production database. The live follow-up test uses disposable workspaces only.
