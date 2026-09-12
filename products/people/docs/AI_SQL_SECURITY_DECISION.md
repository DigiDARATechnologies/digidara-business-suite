# AI SQL Security Decision

The old `backend/services/ai_hr_service.py` path asked an LLM to write SQL and executed it against the HR database. Prompt rules, SELECT text checks and employee-ID substring checks do not enforce tenant, row or field authorization.

Phase 1 decision: `AI_SQL_ENABLED` defaults to `false`. Database-query intent returns `AI_SQL_DISABLED` without generating or executing SQL. Production must keep it false; enabling the flag is a temporary development-only escape hatch and is not approved for multi-tenant deployment.

The future replacement is a typed tool registry whose server-side tools accept TenantContext, enforce permission/entitlement/data scope, execute fixed parameterized queries, minimize output and emit AI audit receipts. No agent redesign is part of Phase 1.
