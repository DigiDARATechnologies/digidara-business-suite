# DigiDARA AI Powered CRM — Master Feature Inventory

Consolidated from `API_INVENTORY.md`, `DATABASE_INVENTORY.md`, `CRM_SCREEN_INVENTORY.md`,
`BACKEND_RAW_NOTES.md`, `SAAS_READINESS_AUDIT.md`, `AI_CRM_CAPABILITY_AUDIT.md`,
`INTEGRATION_INVENTORY.md`. Full evidence (file/line) lives in those source documents — this
file is the cross-referenced summary matrix requested by the audit brief. Status vocabulary
exactly as defined in the audit brief.

| Category | Module | Feature | Status | Frontend | Backend | API | AI Support | Tenant Scoped | Evidence source | Notes |
|---|---|---|---|---|---|---|---|---|---|---|
| Foundation | Auth | Login (email/login_id + password) | IMPLEMENTED | Login.jsx | routes/auth.py | POST /auth/login | No | N/A (single tenant) | API_INVENTORY §auth | |
| Foundation | Auth | WhatsApp OTP 2FA | IMPLEMENTED | Login.jsx | routes/auth.py | POST /auth/verify-otp, /resend-otp | No | N/A | BACKEND_RAW_NOTES §1 | HMAC-digested OTP, never stored raw |
| Foundation | Auth | Self-service signup | NOT FOUND | — | — | — | No | — | SAAS_READINESS_AUDIT §B | Accounts admin-provisioned only |
| Foundation | Auth | Forgot-password / reset flow | NOT FOUND | — | — | — | No | — | SECURITY_AUDIT #8 | Only authenticated change-password exists |
| Foundation | Auth | Logout / token revocation | STUB | — | routes/auth.py | POST /auth/logout | No | — | API_INVENTORY §auth | No-op, stateless JWT |
| Foundation | RBAC | Page/action permissions | IMPLEMENTED | permissions.js, can() throughout | permissions.py, RolePermission | GET/PUT /settings/permissions | No | N/A | BACKEND_RAW_NOTES §1 | Consistently applied across all business routes |
| Foundation | RBAC | Row-level scoping | IMPLEMENTED | — | scoped()/scoped_query() per module | — | Partially (AI re-checks) | N/A | BACKEND_RAW_NOTES §1 | Ownership-based, not tenant-based |
| Foundation | RBAC | Custom role creation | IMPLEMENTED | Employees.jsx roles tab | routes/employees.py | POST /employees/roles | No | N/A | CRM_SCREEN_INVENTORY §14 | |
| Foundation | Org | Organization/workspace entity | NOT FOUND | — | — | — | No | — | SAAS_READINESS_AUDIT §C | Singleton CompanySettings only |
| Foundation | Org | Company profile settings | IMPLEMENTED | Settings.jsx | routes/settings.py | GET/PUT /settings/company | No | N/A | CRM_SCREEN_INVENTORY §15 | No logo/branding beyond text |
| Foundation | Navigation | Sidebar/topbar nav, global search | IMPLEMENTED | Sidebar.jsx, Topbar.jsx | routes/search.py | GET /search | No | N/A | CRM_SCREEN_INVENTORY cross-cutting | Real backend search, debounced |
| Foundation | Notifications | In-app notification feed | IMPLEMENTED | Topbar bell dropdown | routes/notifications.py | GET/POST /notifications | No | N/A | API_INVENTORY §notifications | No push/SMS/email delivery of notification itself |
| Foundation | Activity | Audit/activity log | PARTIALLY IMPLEMENTED | Reports "activity" feed | models/activity.py, log_activity() | GET /reports/activity | No | N/A | DATABASE_INVENTORY | Generic log, not a full audit trail of every change |
| Foundation | Saved views | Per-user saved filters | IMPLEMENTED | Leads.jsx | routes/saved_views.py | GET/POST/DELETE /saved-views | No | N/A | API_INVENTORY §saved_views | Permission gate hardcoded to `leads` page |
| Foundation | Custom fields | User-definable custom fields | NOT FOUND | — | — | — | — | — | DATABASE_INVENTORY | Schema is fixed; no custom-field mechanism |
| Foundation | Import/export | CSV export (customers, reports) | IMPLEMENTED | Customers.jsx, Reports.jsx | routes/customers.py, reports.py | GET /customers/export, /reports/export | No | N/A | API_INVENTORY | No bulk *import* found (only integration-driven ingestion) |
| Leads | Core | Lead CRUD | IMPLEMENTED | Leads.jsx | routes/leads.py | full CRUD | Scoring only | N/A | API_INVENTORY §leads | 847-line richest frontend screen |
| Leads | Core | Lead list/filter/search/paginate | IMPLEMENTED | Leads.jsx DataTable | routes/leads.py | GET /leads | No | N/A | CRM_SCREEN_INVENTORY §3 | Real server pagination+filter+search |
| Leads | Core | Kanban/pipeline drag-drop view | IMPLEMENTED | Leads.jsx | routes/leads.py | PUT /leads/:id | No | N/A | CRM_SCREEN_INVENTORY §3 | Real HTML5 DnD, status update on drop |
| Leads | Assignment | Manual assignment + notification | IMPLEMENTED | Leads.jsx | lead_assignment_service.py | POST /leads/bulk, PUT /leads/:id | No | N/A | BACKEND_RAW_NOTES §7 | No auto/round-robin assignment algorithm exists |
| Leads | Scoring | AI lead scoring (deterministic + LLM overlay) | IMPLEMENTED | Leads.jsx drawer | ai_service.py, lead_scoring_service.py | POST /leads/:id/classify, /score-all | Yes (Groq) | N/A | BACKEND_RAW_NOTES §7 | Real explainable algorithm, not a constant |
| Leads | Dedup | Duplicate detection | IMPLEMENTED | Leads.jsx "Find duplicates" | routes/leads.py | GET /leads/duplicates | No | N/A | API_INVENTORY §leads | Phone/email grouping |
| Leads | Bulk ops | Bulk status/tag/assign/delete | IMPLEMENTED | Leads.jsx bulk bar | routes/leads.py | POST /leads/bulk | No | N/A | CRM_SCREEN_INVENTORY §3 | |
| Leads | Follow-up | AI follow-up automation (generate/send/pause/resume) | IMPLEMENTED | Leads.jsx drawer, AIFollowups.jsx | routes/ai_followups.py | full set (see API_INVENTORY) | Yes (Groq), semi-autonomous send | N/A | AI_CRM_CAPABILITY_AUDIT | Only genuinely autonomous AI action in the product |
| Leads | Follow-up | Follow-up analytics | PARTIALLY IMPLEMENTED | AIFollowups.jsx | routes/ai_followups.py::analytics | GET /ai-followups/analytics | No | N/A | API_INVENTORY §ai_followups | response_rate/conversion_rate/avg_time hardcoded to 0 |
| Leads | Acknowledgement | Auto lead-ack message (WA+Email) | IMPLEMENTED | — | lead_acknowledgement_service.py | POST /leads/ | No | N/A | BACKEND_RAW_NOTES §7 | |
| Leads | Lost reasons | Canonicalized lost-reason taxonomy | IMPLEMENTED | Leads.jsx | lost_reason_service.py | PUT /leads/:id | No | N/A | BACKEND_RAW_NOTES §7 | 8-category taxonomy, validated |
| Leads | Ingestion | Webhook / WhatsApp-bot / website sync | IMPLEMENTED | Leads.jsx "Sync connected sources" | routes/integrations.py, external_sources.py | POST /integrations/leads, /external-sources/sync-website-leads | scoring on ingest | N/A | INTEGRATION_INVENTORY | HMAC-verified; website sync heuristic/fragile |
| Leads | Conversion | Lead→customer conversion (on `won`) | IMPLEMENTED | Leads.jsx / Customers.jsx | routes/leads.py, customers.py | PUT /leads/:id (auto), POST /customers | Welcome msg via ack service | N/A | API_INVENTORY | |
| Customers | Core | Customer CRUD, 360° view | IMPLEMENTED | Customers.jsx | routes/customers.py | full CRUD + /360 | "ai_summary" label, actually deterministic | N/A | API_INVENTORY §customers | Mislabeled AI — plain Python templating, not LLM |
| Customers | Notes/Docs | Notes + document upload/download | IMPLEMENTED | Customers.jsx drawer | routes/customers.py | POST /customers/:id/notes, /documents | No | N/A | API_INVENTORY | No server-side upload size cap (SECURITY_AUDIT #11) |
| Customers | Reviews | Google review sync + review-request send | IMPLEMENTED | Customers.jsx | google_reviews_service.py | POST /customers/:id/sync-review, /send-review | No | N/A | INTEGRATION_INVENTORY | Real Google Places API integration |
| Customers | Bulk ops | Bulk actions on customer list | NOT FOUND | — | — | — | — | — | CRM_SCREEN_INVENTORY §4 | No row-selection on Customers page (contrast w/ Leads) |
| Sales Pipeline | Deals/Opportunities | Separate deal/opportunity entity | NOT FOUND | — | — | — | — | — | DATABASE_INVENTORY | No `Deal` model; `Lead.deal_value` is a plain field, not a distinct pipeline object |
| Sales Pipeline | Forecasting | Sales forecasting | NOT FOUND | — | — | — | — | — | API_INVENTORY §reports | No forecasting endpoint found |
| Sales Pipeline | Pipeline analytics | Funnel / conversion analytics | IMPLEMENTED | Dashboard.jsx, Reports.jsx | routes/reports.py | GET /reports/pipeline-funnel etc. | No | N/A | API_INVENTORY §reports | Real live SQL aggregation |
| Marketing | Campaigns | Campaign CRUD | IMPLEMENTED | Campaigns.jsx | routes/campaigns.py | full CRUD | No | N/A | API_INVENTORY §campaigns | |
| Marketing | Campaigns | Campaign "send" (real delivery) | **STUB / FAKE** | Campaigns.jsx "Send Now" | routes/campaigns.py::send() | POST /campaigns/:id/send | No | N/A | API_INVENTORY §campaigns, SECURITY_AUDIT #6 | Never calls WhatsApp/email service; fabricates 42%/12% metrics |
| Marketing | Campaigns | Campaign scheduling | STUB (inert) | Campaigns.jsx | routes/campaigns.py | POST /campaigns/:id/schedule | No | N/A | BACKEND_RAW_NOTES §3 | `scheduled_at` set but nothing ever reads it back |
| Marketing | Campaigns | Audience segmentation | PROTOTYPE | Campaigns.jsx | routes/campaigns.py | — | No | N/A | CRM_SCREEN_INVENTORY §10 | 5 hardcoded audience labels, not a real segment builder |
| Marketing | Campaigns | A/B testing, drip/nurture campaigns | NOT FOUND | — | — | — | — | — | CRM_SCREEN_INVENTORY §10 | No such capability found |
| Marketing | Templates | Message templates (WhatsApp) | IMPLEMENTED | Settings.jsx | config.py, whatsapp_service.py | — | No | N/A | BACKEND_RAW_NOTES §4 | Multiple named configurable templates |
| Communication | Direct messaging | Single/bulk WhatsApp send to customers | IMPLEMENTED | Communication.jsx | routes/communication.py | POST /communication/quick-send, /bulk-whatsapp | No | N/A | API_INVENTORY §communication | Bulk capped at 200; client-side search over possibly-truncated list |
| Communication | History | Message log / delivery history | IMPLEMENTED | Communication.jsx, Leads/Customers drawers | routes/communication.py | GET /communication/message-log | No | N/A | API_INVENTORY | |
| Communication | AI summaries | Thread summarization | IMPLEMENTED | Communication.jsx | ai_service.py::summarize_communication | POST /communication/summaries | Yes (Groq, hardcoded model) | N/A | BACKEND_RAW_NOTES §2 | |
| Communication | WhatsApp bot viewer | Read-only bot conversation viewer | IMPLEMENTED | WhatsAppMessages.jsx | routes/communication.py (reads bot DB) | GET /communication/whatsapp-sessions, -history | Displays pre-computed summaries | N/A | CRM_SCREEN_INVENTORY §12 | Client-side search only |
| Email | Core | Transactional email sending | IMPLEMENTED | (backend-triggered, no standalone compose UI) | email_service.py | via various routes | No | N/A | INTEGRATION_INVENTORY | Gmail SMTP, not a dedicated provider |
| Email | Bulk/campaign email | Bulk email campaigns | **STUB / FAKE** | Campaigns.jsx (channel=Email) | routes/campaigns.py | POST /campaigns/:id/send | No | N/A | SECURITY_AUDIT #6 | Same fake-send issue as WhatsApp campaigns |
| Email | Tracking | Open/click tracking | NOT FOUND | — | — | — | — | — | API_INVENTORY | No tracking pixels/links found |
| WhatsApp | Core | Real Meta Cloud API send (transactional) | IMPLEMENTED | multiple screens | whatsapp_service.py | multiple routes | No | N/A | INTEGRATION_INVENTORY | |
| WhatsApp | Bulk | Bulk WhatsApp send | IMPLEMENTED | Communication.jsx | routes/communication.py | POST /communication/bulk-whatsapp | No | N/A | API_INVENTORY | Capped 200/call, sequential |
| WhatsApp | Inbound/replies | Delivery status / reply receipt on CRM side | NOT FOUND | — | — | — | — | — | BACKEND_RAW_NOTES §4 | CRM has no inbound webhook; only the separate standalone bot receives replies |
| WhatsApp | Bot | Full conversational bot (separate app) | IMPLEMENTED | bot's own admin.html | bot_updated.py | own routes | Yes (OpenAI/Ollama) | N/A | INTEGRATION_INVENTORY | Standalone deployable, network-integrated only |
| SMS | Core | Any SMS capability | NOT FOUND | — | — | — | — | — | INTEGRATION_INVENTORY | Entirely absent |
| Voice | Core | Any calling capability | NOT FOUND | — | — | — | — | — | INTEGRATION_INVENTORY | Entirely absent |
| Customer Service | Tickets | Support ticketing | **DEAD SCHEMA** | — | — | — | — | — | DATABASE_INVENTORY | `support_tickets`/`ticket_history` DDL exists in schema.sql, no model, no route — explicitly removed feature |
| Customer Service | Knowledge base | KB / self-service help | NOT FOUND (CRM side) | — | — | — | — | — | INTEGRATION_INVENTORY | Only `bot_updated.py`'s flat-file knowledge.txt, unrelated to CRM |
| Automation | Workflow engine | Trigger→condition→action execution | PARTIALLY IMPLEMENTED | Workflows.jsx | workflow_service.py::run_lead_workflows | routes/workflows.py + inline in leads.py update() | No | N/A | BACKEND_RAW_NOTES §6 | Real executor, but only `lead status_changed` trigger; `task` entity type schema-legal but dead |
| Automation | Workflow actions | assign/notify/WhatsApp/email actions | IMPLEMENTED | Workflows.jsx modal | workflow_service.py::execute_action | — | No | N/A | BACKEND_RAW_NOTES §6 | 4 real action types |
| Automation | Workflow builder UI | Visual/drag-drop builder | NOT FOUND | — | — | — | — | — | CRM_SCREEN_INVENTORY §9 | Single form modal, not a canvas/node builder |
| Automation | Scheduler | Time-based/recurring triggers | NOT FOUND | — | — | — | — | — | BACKEND_RAW_NOTES §3 | Only AI-followup has a scheduler (test-mode thread); no cron for workflows/campaigns |
| Analytics | Reports | 14 live SQL report endpoints | IMPLEMENTED | Reports.jsx, Dashboard.jsx | routes/reports.py | GET /reports/* | No | N/A | API_INVENTORY §reports | Confirmed no hardcoded sample data anywhere |
| Analytics | AI-generated reports | Natural-language report generation | PARTIALLY IMPLEMENTED | AIChat.jsx | ai_copilot.py | POST /ai-chat/ask | Yes (Groq, read-only) | N/A | AI_CRM_CAPABILITY_AUDIT | Ad hoc Q&A only, cannot persist/create a saved report |
| AI | Chat/Copilot | Conversational CRM Q&A | IMPLEMENTED (read-only) | AIChat.jsx | ai_copilot.py | POST /ai-chat/ask | Core feature | N/A | AI_CRM_CAPABILITY_AUDIT | 12 read-only tools, no write capability |
| AI | Chat/Copilot | Conversation memory | IMPLEMENTED | AIChat.jsx sidebar | models/ai_interaction.py | GET /ai-chat/conversations, /history | Yes | N/A | AI_CRM_CAPABILITY_AUDIT | Backend-persisted, pruned retention |
| AI | Chat/Copilot | Record CRUD from chat | NOT FOUND | — | — | — | — | — | AI_CRM_CAPABILITY_AUDIT | No write tool exists |
| AI | Chat/Copilot | Campaign/workflow ops from chat | NOT FOUND | — | — | — | — | — | AI_CRM_CAPABILITY_AUDIT | No such tool exists |
| SaaS | Multi-tenancy | Tenant/organization isolation | NOT FOUND | — | — | — | — | NOT SCOPED | SAAS_READINESS_AUDIT §A | No tenant column on any of 25 models |
| SaaS | Billing | Subscription/plan/payment | NOT FOUND | — | — | — | — | — | SAAS_READINESS_AUDIT §D/E | Zero evidence anywhere in repo |
| SaaS | Onboarding | Signup/org-creation wizard | NOT FOUND | — | — | — | — | — | SAAS_READINESS_AUDIT §J | |
| Education (side module) | Courses/Batches/Students | Full CRUD, seeded | **DEAD CODE** | — (no frontend screens reference it) | routes/education.py (unregistered blueprint) | 404 on all /api/education/* | No | N/A | API_INVENTORY §education | Fully coded but blueprint never registered + missing permission page key |
