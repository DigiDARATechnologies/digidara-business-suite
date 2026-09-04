# Phase 1 RBAC Permission Matrix

Permissions are centralized in `backend/authorization.py`. `require_admin` is now only a compatibility alias backed by `employee.read`; new routes should use named permissions directly.

| Permission | Platform Super Admin | Company Admin | HR Admin | Employee |
|---|---:|---:|---:|---:|
| `employee.read` | Yes | Yes | Yes | No |
| `employee.create` | Yes | Yes | Yes | No |
| `employee.update` | Yes | Yes | Yes | No |
| `employee.delete` | Yes | Yes | No | No |
| `employee.self.read` | Yes | Yes | Yes | Yes |
| `employee.self.update` | Yes | Yes | Yes | Yes |
| `documents.read` | Yes | Yes | Yes | Yes, self only |
| `documents.upload` | Yes | Yes | Yes | Yes, self only |
| `documents.delete` | Yes | Yes | Yes | Yes, self only |
| `tenant.settings.read` | Yes | Yes | Yes | Yes |
| `tenant.settings.update` | Yes | Yes | No | No |

`PLATFORM_SUPER_ADMIN` is represented for the requested initial foundation but is not yet provisioned or exposed through UI. Production platform support access still requires MFA/step-up and a separate audited control-plane workflow.

Permissions do not replace row scope: document and employee functions apply self-versus-tenant checks independently. Frontend role checks remain UX compatibility only.

Phase 2A adds `payroll.read`, `payroll.manage`, `payroll.finalize`, `payroll.self.read`, `leave.approve`, `notifications.read`, `reports.read`, and `integrations.manage`. Company Admin has all; HR Admin has payroll read, leave approval, notifications and reports; Employee has payroll self-read and notifications. Platform Super Admin inherits the wildcard but still has no approved tenant-impersonation workflow.
