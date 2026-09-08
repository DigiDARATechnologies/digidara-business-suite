# DigiDARA Finance access matrix

The current supported roles are `User` and `Admin`. Authentication (`protect`) and authorization (`authorizeRoles`) are separate controls.

| Area | Methods and routes | Authentication | Role | Risk | Policy |
| --- | --- | --- | --- | --- | --- |
| Authentication | `POST /api/auth/login` | No | Public | Medium | Rate limited; generic credential failure |
| Registration | `POST /api/auth/register` | No | Development only | High | Rate limited; returns 403 in production |
| Current profile | `GET/PUT /api/auth/profile` | Yes | User, Admin | Medium | Safe profile fields only; role/status/permissions ignored |
| Students | `GET /api/students[/id]` | Yes | User, Admin | Low | Authenticated read |
| Students | `POST/PUT /api/students[/id]` | Yes | User, Admin | Medium | Authenticated operational write |
| Students | `DELETE /api/students/:id` | Yes | Admin | High | Privileged destructive action |
| Clients | `GET /api/clients[/id]` | Yes | User, Admin | Low | Authenticated read |
| Clients | `POST/PUT /api/clients[/id]` | Yes | User, Admin | Medium | Authenticated operational write |
| Clients | `DELETE /api/clients/:id` | Yes | Admin | High | Privileged destructive action |
| Invoices | `GET /api/invoices[/id]`, `GET /next-number` | Yes | User, Admin | Low | Authenticated read |
| Invoices | `POST/PUT /api/invoices[/id]` | Yes | User, Admin | Medium | Authenticated billing write |
| Invoices | `DELETE /api/invoices/:id` | Yes | Admin | High | Privileged destructive action |
| Expenses | `GET /api/expenses[/id]` | Yes | User, Admin | Low | Authenticated read |
| Expenses | `POST/PUT /api/expenses[/id]` | Yes | User, Admin | Medium | Authenticated operational write |
| Expenses | `DELETE /api/expenses/:id` | Yes | Admin | High | Privileged destructive action |
| Payments | `GET /api/payments/...` | Yes | User, Admin | Low | Authenticated history and position |
| Payments | `POST /api/payments/invoice/:id`, `/student/:id` | Yes | User, Admin | Medium | Transactional payment recording with actor ID |
| Payment reversal | `POST /api/payments/:id/reverse` | Yes | Admin | High | Transactional status reversal; no physical deletion; safe audit log |
| Reports | `GET /api/reports/dashboard`, `POST /generate` | Yes | User, Admin | Low/Medium | Authenticated finance reporting |
| Company settings | `GET /api/settings/company-profile` | Yes | User, Admin | Low | Authenticated read |
| Company settings | `PUT /api/settings/company-profile` | Yes | Admin | High | Privileged organization configuration |
| AI insights | `GET /api/ai-insights/*` | Yes | User, Admin | Low | Verified finance context only |
| AI report | `POST /api/ai-insights/report` | Yes | User, Admin | Medium | Authenticated and rate limited |
| Chatbot | `POST /api/chatbot` | Yes | User, Admin | Medium | Authenticated, validated, rate limited, scoped intents |

There is currently no user-administration API and no persisted disabled-user field. Those controls require a separately designed administrative lifecycle rather than overloading the profile endpoint.
