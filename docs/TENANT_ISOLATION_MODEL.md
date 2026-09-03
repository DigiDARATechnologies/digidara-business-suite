# Tenant Isolation Model — Phase 1

## Boundary

`tenants` is the canonical organization record. `tenant_memberships` links a global `users` identity to a tenant, optional employee profile, canonical role and status. A user may have multiple memberships, although the current UI supports only one active membership per login.

The JWT contains `user_id` and `membership_id`, not an authoritative tenant or role. `backend/middleware/auth.py` reloads the membership and tenant on every protected request, rejects missing/ambiguous/inactive membership or tenant, and creates `g.tenant_id`, `g.membership`, `g.employee_id`, `g.user_role` and `g.permissions`. Browser tenant headers/IDs are ignored.

Phase 1 creates legacy tenant `DigiDARA` (`digidara`) and backfills all current tenant-owned tables. `employees.tenant_id` and other tenant columns become non-null. Existing users receive memberships derived from their legacy Admin/Employee role.

## Query rule

Every tenant-owned object query uses both object and tenant identity: `WHERE id=%s AND tenant_id=%s`. Lists, alternate email lookup, mutations, company profile, documents and self-service queries follow the same rule. A foreign-tenant object probe returns 404.

Self-service routes under `/api/me` derive the employee from `g.employee_id`. Compatibility routes validate supplied IDs with `can_access_employee`; employees cannot select another profile.

## Covered in Phase 1

- employee list/detail/email lookup/create/update/delete and dashboard aggregation;
- employee attendance/history and check-in compatibility paths;
- leave apply/history/stats/cancel compatibility paths;
- document list/upload/download/delete;
- company profile read/write;
- HikCentral legacy-tenant import.

Other HR domains have tenant columns backfilled but their full controller-by-controller conversion remains a next-phase risk; they must not be exposed to multiple tenants until converted and tested.

Phase 2A converted those remaining existing database domains: both payroll stores, approvals, notifications, attendance aggregations, activity, resignation and scheduled processing. External integrations remain restricted to legacy DigiDARA until configuration becomes tenant-owned.

## Tests

`backend/tests/tenancy/test_tenant_context.py` verifies server resolution and inactive/missing rejection. `test_employee_isolation.py` creates logical Tenant A/Tenant B records and proves Tenant A list/search/get/update/delete cannot expose Tenant B. Authorization and document safety tests cover self access and private storage predicates.
