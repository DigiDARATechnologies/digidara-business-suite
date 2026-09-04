# Tenant Coverage Matrix

| Domain/table | Query locations | Column | Request filtering | Tests | Job safety | Status |
|---|---|---:|---:|---:|---:|---|
| Employees/users/memberships | employees/auth/me | Yes | Yes | Yes | N/A | COMPLETE |
| Documents | documents/me/profile UI | Yes | Yes/private | Yes | N/A | COMPLETE |
| Attendance/check-ins | attendance/checkin/me | Yes | Yes | Yes | Tenant loop | COMPLETE |
| Leave/approvals | leave/approvals | Yes | Yes | Yes | N/A | COMPLETE |
| Payroll/payments | payroll/payments/admin_payroll | Yes | Yes | Yes | N/A | COMPLETE |
| Resignations/activity | resignation/activity | Yes | Yes | Structural | Tenant loop | COMPLETE |
| Notifications/events/announcements | notifications | Yes | Yes | Structural | Generated per request | COMPLETE |
| Company profile/settings | settings | Yes | Yes | Existing | N/A | COMPLETE |
| Dashboard/reports/analytics | employee/attendance/payroll aggregate APIs; frontend charts | Yes | APIs scoped | Structural | N/A | COMPLETE |
| Exports | browser-side rendering/downloads only; no server export artifact endpoint found | N/A | Inherits scoped APIs | Indirect | N/A | COMPLETE for existing behavior |
| HikCentral | sync_service | Legacy tenant | Explicit | Structural | Explicit | PARTIAL |
| WhatsApp/email | attendance report/leave alerts/mail | Tenant caller for report | Recipient config remains global | Structural | Tenant loop | PARTIAL |
| Performance | frontend navigation/content only; no backend tables/routes | No module | N/A | N/A | N/A | NOT STARTED (not present) |
| Recruitment/onboarding | no backend tables/routes | No module | N/A | N/A | N/A | NOT STARTED (not present) |
| Cache/Redis | none found; rate limiter memory only | N/A | N/A | N/A | N/A | COMPLETE inventory |

HikCentral and outbound messaging remain unsuitable for arbitrary Tenant B configuration because credentials/recipients are process-global. They are isolated to the verified legacy tenant or invoked within an explicit tenant loop, but require per-tenant integration records before general SaaS enablement.
