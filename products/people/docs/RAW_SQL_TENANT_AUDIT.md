# Raw SQL Tenant Audit

The backend uses direct parameterized SQL rather than an ORM. Phase 2A reviewed `backend/routes/*.py` and `backend/services/*.py` references to employees, attendance, check-ins, leave, payments/payroll, activity, documents, resignations, notifications, announcements, events and company profile.

Converted query groups: employee CRUD/aggregates; attendance detail/month/week/summary; check-in self/admin; leave/self/approvals; both payment/payroll APIs including bulk finalization; activity; resignation; notifications; company profile; document access; scheduled resignation/attendance reports; HikCentral attendance writes.

Tenant joins now match both business key and tenant where sensitive joined data is returned. Object mutations include tenant ID and return non-disclosing not-found results. Inserts take tenant from `g` or trusted job context. Dynamic identifier interpolation remains limited to reviewed allow-lists/schema migration code.

Remaining exceptions:

- identity tables (`users`, refresh/reset/activation tokens) are global by design and resolve through memberships;
- `leads` is platform/public lead data, not tenant HR data;
- schema discovery/DDL uses table/column identifiers from hard-coded dictionaries;
- legacy HikCentral source PostgreSQL query is global but its sink is deliberately pinned to legacy DigiDARA until per-tenant connections/mappings exist;
- AI SQL functions remain in source but the execution path is disabled by default and is not approved for production.

No ORM `.get()` or cache lookup layer exists. Re-run the repository SQL audit whenever a tenant-owned query is added.
