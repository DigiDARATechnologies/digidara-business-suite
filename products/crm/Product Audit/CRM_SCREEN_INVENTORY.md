# DigiDARA AI Powered CRM — Frontend Screen Inventory (Forensic Audit)

Scope: `frontend/src/**` only, read in full (App.jsx, every file in `pages/`, every file in `components/**`, `api/client.js`, `context/AuthContext.jsx`, `permissions.js`, `constants/leadOptions.js`, `utils/text.js`, `package.json`). Backend is NOT verified here (a separate agent audits it) — every endpoint below is exactly what the frontend calls; whether it exists/works on the server is unconfirmed unless noted.

Stack confirmed from `frontend/package.json`: React 18.2, react-router-dom 6.28, axios 1.7.9, recharts 2.13.3, @tabler/icons-react 3.31.0, Vite 5.4.11. **No** Stripe/Razorpay/payment SDK, **no** state-management library beyond React context, **no** i18n library. Confirmed by full read of `package.json` and a repo-wide grep (see "Cross-cutting findings" at bottom).

Routing source of truth: `frontend/src/App.jsx` (lines 62-89). All routes are lazy-loaded and wrapped in `PrivateRoute` (checks `useAuth()` + `permissions.can(user, page)`), itself wrapped in `Shell` (`components/Layout/Shell.jsx` → `Sidebar` + `Topbar`). An `AppErrorBoundary` class component catches render errors app-wide and shows a "could not load this screen" fallback with a button that clears localStorage and returns to `/login` — so a crash in one screen does not blank the whole app, but it does dump the user out of the screen entirely (no partial recovery).

Two routes are redirects, not screens: `/ai-copilot` → `/ai-chat`, `/notifications` → `/dashboard` (there is no standalone notifications page; notifications live only in the Topbar bell dropdown).

---

## 1. Login — `/login`

- **Purpose**: Single sign-in screen for both "Admin" and "Staff" login types, with a mandatory WhatsApp OTP second factor. File: `frontend/src/pages/Login.jsx` (96 lines, read in full).
- **Frontend files**: `pages/Login.jsx`, `context/AuthContext.jsx` (login/verifyOtp/resendOtp), `api/client.js`.
- **Backend calls**: `POST /auth/login` `{email, password, login_type}`, `POST /auth/verify-otp` `{challenge_id, otp}`, `POST /auth/resend-otp` `{challenge_id}` (all via `AuthContext.jsx` lines 108-121).
- **Forms**: (1) Login form — email/login-ID, password, a segmented "Admin Login"/"Staff Login" toggle (`loginType` state only, sent as `login_type`); fields start `readOnly` until focused (`credentialsEditable`), presumably an anti-autofill/anti-bot trick. (2) OTP form — 6-digit numeric input with resend-countdown timer (`resendIn`).
- **Tables/lists**: none.
- **Search**: none.
- **Bulk actions**: none.
- **Modals/dialogs**: none (single-page state machine between login form and OTP form).
- **Charts**: none.
- **Embedded AI**: none.
- **Permission/role gating**: N/A (pre-auth screen). The two "login types" are just a label passed to the backend, not a client-side permission gate.
- **Loading/error/empty states**: Loading state via `Button` disabled + "Sending OTP..."/"Verifying..." text; errors surface via `Toast` reading `error.response?.data?.message`; if the login response itself carries a `challenge_id` (e.g. OTP required signalled through an error), it recovers into the OTP step. Theme toggle persisted to `localStorage`.
- **Signup/onboarding check**: **CONFIRMED NONE.** There is no signup form, no "create account," no multi-step onboarding wizard, and no "create organization/workspace" step anywhere in this file or anywhere else in `frontend/src` (repo-wide grep below confirms zero matches for `tenant`, `create.?organization`, `create.?org`, `workspace.?create`). This is a single-tenant, pre-provisioned-user login only.
- **Status**: **IMPLEMENTED** (as a login+OTP flow; no way to independently verify OTP delivery without the backend, but the frontend logic is complete and coherent).

---

## 2. Dashboard — `/dashboard`

- **Purpose**: Owner/staff business overview — lead volume, conversion, loss reasons, pipeline snapshot. Adapts copy for staff (`isStaff = user.role !== "admin"`) to "My lead overview" vs "Business lead overview." File: `frontend/src/pages/Dashboard.jsx` (120 lines, read in full).
- **Frontend files**: `pages/Dashboard.jsx`, `components/UI/KpiCard.jsx`, `components/UI/Card.jsx`.
- **Backend calls**: `GET /reports/owner-overview?trend_months=N`; on load, if the user is not staff and hasn't synced yet this session, it also fires `POST /communication/sync-whatsapp-leads` and `POST /external-sources/sync-website-leads` (both `.catch(() => null)`, i.e. silently ignored if they fail) before loading the overview.
- **Forms**: none (only a `<select>` to change the trend window: 3/6/12 months, re-fetches on change).
- **Tables/lists**: none — everything is KPI cards or chart/insight cards.
- **Search**: none.
- **Bulk actions**: none.
- **Modals/dialogs**: none.
- **Charts**: **recharts**, all fed from `GET /reports/owner-overview` response (`data.owner.*`) — no hardcoded numbers observed. `CategoryPerformance` (BarChart: total/open/won/lost by business line), `ConversionByLine` (horizontal BarChart, conversion % by line), `LeadTrend` (LineChart: leads/won/lost over N months, with a period `<select>`). Plus two non-recharts "insight" panels built as styled lists with inline-width bars: `SourcePerformance` (source → leads/won/conversion) and `LossIntelligence` (loss reason → count/share, with a dropdown that deep-links to `/leads?status=lost&lost_reason=...`). `PipelineSnapshot` renders stage cards linking to filtered `/leads`.
- **Embedded AI**: none directly on this screen (the two POST syncs are automation, not AI).
- **Permission/role gating**: No `can()` checks on this page itself — route-level gating is enforced by `PrivateRoute page="dashboard"` in App.jsx, and content only *varies* by `user.role === "admin"` (copy text and whether the source-sync POSTs fire), not hidden by permission action checks.
- **Loading/error/empty states**: Explicit loading card ("Loading business insights..."), explicit error card with a "Try again" retry button; each chart/list also independently renders an empty-state string ("No lead-source data available yet.", etc.) when its array is empty.
- **Status**: **IMPLEMENTED** (fully wired to a real backend aggregate endpoint; no mock data found).

---

## 3. Leads — `/leads`

- **Purpose**: Full lead-management workspace — table/pipeline (kanban) views, advanced filters, saved views, bulk actions, per-lead drawer with AI scoring and AI follow-up automation controls. File: `frontend/src/pages/Leads.jsx` (847 lines, read in full — the largest and most feature-dense page in the app).
- **Frontend files**: `pages/Leads.jsx`, `components/shared/DataTable.jsx`, `components/UI/Drawer.jsx`, `components/UI/Badge.jsx`, `constants/leadOptions.js` (lost-reason list).
- **Backend calls** (17 distinct endpoints):
  - `GET /leads` (paginated list, query params: search/source/lost_reason/city/service/tag/min_value/max_value/expected_from/expected_to/status/segment/stage/lead_category/page/per_page)
  - `GET /leads/overview` (segment counters)
  - `GET /leads/assignees` (staff list, only if `can(user,"leads","assign")`)
  - `GET /settings/lead-options` (course/internship/service dropdown option lists)
  - `GET /saved-views?module=leads`, `POST /saved-views`
  - `POST /leads` (create), `PUT /leads/:id` (update, incl. inline pipeline drag-drop status change), `DELETE /leads/:id`
  - `POST /leads/:id/classify` (single AI classify), `POST /leads/score-all` (bulk AI rescoring)
  - `GET /leads/:id/timeline`
  - `POST /leads/bulk` `{ids, action, value, lost_reason}` (bulk status/tag/assign/delete)
  - `POST /communication/sync-whatsapp-leads`, `POST /external-sources/sync-website-leads` ("Sync connected sources" button)
  - `GET /leads/duplicates` ("Find duplicates" button)
  - `POST /communication/quick-send` (per-lead WhatsApp/Email compose-and-send)
  - AI follow-up sub-block inside the lead drawer: `GET /ai-followups/lead/:id`, `POST /ai-followups/lead/:id/generate`, `POST /ai-followups/history/:id/send`, `POST /ai-followups/lead/:id/pause`, `POST /ai-followups/lead/:id/resume`, `POST /ai-followups/lead/:id/manual`
- **Forms**: (1) Add/Edit Lead form (`LeadForm`, in a `Drawer`) — category picker (Course/Internship/Client Project), name, phone, email, qualification, course/internship/business-name+service selects (conditionally shown per category), internship duration, status, source, assigned staff (if permitted), Why-Lost reason + free-text detail (conditional on status=lost), notes. (2) WhatsApp/Email message composer drawer with editable body + live token substitution. (3) Advanced filter panel — 9 fields (search, source, priority/tag, lost reason, city, service, min/max deal value, expected-close date range) plus "Save View" name input.
- **Tables/lists**: `DataTable` (real, server-driven): columns = select-checkbox, Lead (name/email/phone), Category badge, Interest, Source, Assigned Staff, Priority badge, Stage badge, row actions (edit/WhatsApp/email icons). **Pagination is real and server-side** (`page`/`per_page`, `resultTotal` from API, Previous/Next controls). **Sorting: none** — no column-header sort found. **Filtering is real/server-side** (all filters are query params sent to `GET /leads`), not client-side array filtering. Also a duplicate **mobile card list** rendering the same data. A **Kanban/pipeline view** (`view === "pipeline"`) with genuine HTML5 drag-and-drop (`draggable`, `onDragStart`, `onDrop`) between status columns, each column capped at 10 visible cards with a "Show More" expander.
- **Search**: Real backend search — the "Search" field inside Advanced Filters is sent as a `search` query param to `GET /leads` (not a client-side filter of an already-loaded array).
- **Bulk actions**: **Real and extensive.** Row checkboxes + "N leads selected" bar with: Change stage (dropdown, includes a sub-dropdown for Why-Lost reason when "lost" is chosen), Change priority (hot/warm/cold/new), Assign staff (if permitted), Delete selected (danger button) — all posted as one call to `POST /leads/bulk`.
- **Modals/dialogs**: Implemented as `Drawer` (slide-over) rather than modal: Add/Edit Lead drawer, Send Message drawer, Lead-detail drawer (with AI score, AI follow-up controls, and timeline sub-sections).
- **Charts**: none on this page (charts live on Dashboard/Reports).
- **Embedded AI**: **Yes, directly on this screen**, two distinct AI features: (1) **AI lead classification/scoring** — "AI Classify" button on a single lead (`POST /leads/:id/classify`) and "AI rescore" bulk button (`POST /leads/score-all`); the lead drawer displays `ai_score`, `ai_reason`, `ai_score_factors`, `ai_next_best_action`, `ai_scored_at` returned from the backend. (2) **AI follow-up automation** — a whole drawer sub-panel showing automation status/temperature/last & next follow-up/count/engagement score, a textarea previewing the AI-generated message (editable before sending), "Regenerate Message," "Send Now," "Pause/Resume Automation," "Mark Manual Follow-up," and a history list of past follow-up attempts with delivery status. This is real generate→preview→edit→send flow, not just Q&A.
- **Permission/role gating**: Extensive and consistent use of `can(user, "leads", action)` for create/update/delete/assign/classify, and `can(user, "communication", "send")` for the message buttons — action buttons are conditionally rendered, not just disabled, e.g. "Add lead" button, edit icon, delete button in drawer, AI Classify button, assign-staff dropdown in bulk bar and form.
- **Loading/error/empty states**: `Toast` for every error path with a fallback message; DataTable/mobile list both render "No leads match these filters." empty copy; no dedicated top-level loading skeleton for the whole page load (only `DataTable`'s built-in skeleton would show if `loading` were passed to it, but Leads.jsx does not pass a `loading` prop to `DataTable`, so the table just shows stale/empty rows during a refetch rather than a skeleton — a minor gap).
- **Status**: **IMPLEMENTED** (deepest, most complete screen in the app — real pagination, real server search/filter, real bulk actions, real drag-drop kanban, and two working AI integrations against backend endpoints).

---

## 4. Customers — `/customers`

- **Purpose**: Converted-customer management with a "Customer 360" detail drawer (notes, documents, tasks, activity timeline, health score). File: `frontend/src/pages/Customers.jsx` (198 lines, read in full).
- **Frontend files**: `pages/Customers.jsx`, `components/shared/DataTable.jsx`, `components/UI/Drawer.jsx`, `components/UI/KpiCard.jsx`.
- **Backend calls**: `GET /customers` (paginated, filtered), `GET /customers/overview`, `GET /customers/:id/360`, `PUT /customers/:id`, `POST /customers/:id/notes`, `POST /customers/:id/documents` (base64 file upload), `GET /customers/:id/documents/:docId` (blob download), `GET /customers/export` (CSV blob download).
- **Forms**: Add-note form (type + text), document-upload form (file input + description; client-side base64-encodes the file before POSTing — no evidence of multipart/chunked upload, so likely limited to small files), inline relationship-status/last-contacted editors inside the "Overview" tab.
- **Tables/lists**: `DataTable`, real server pagination (`pagination.total`/`pagination.pages`, Previous/Next). **Filtering**: segment tabs (All/Academic/Courses/Internships/Projects) and KPI-card clicks set `status`/`attention`/`segment` filters, all sent as query params to `GET /customers` — real backend filtering. **Search**: a text input submitted via a form (`onSubmit`) that also calls `GET /customers` with a `search` param — real backend search, not client array filtering. **Sorting**: none found. Mobile card list duplicates the same data.
- **Search**: Real backend search (see above), plus an **Export to CSV** button (`GET /customers/export` as blob) — a genuine bulk data export.
- **Bulk actions**: **None found** — no row selection/checkboxes on this page (contrast with Leads, which has full bulk actions). Only the CSV export qualifies as an "all matching records" action.
- **Modals/dialogs**: `Drawer` with 4 tabs: Overview, Activity (timeline), Work & notes (open tasks + notes), Files (upload/list/download documents).
- **Charts**: none.
- **Embedded AI**: A "Next action" field under Overview reads `customer360.ai_summary.next_action` — implies a backend-generated AI summary is displayed, but there is no AI *trigger* button on this page (no "generate" action for this field the way Leads has "AI Classify"); it's a read-only surfaced value. A `health.score`/`health.label` percentage is also shown (unclear if AI-derived or rule-based — backend audit would confirm).
- **Permission/role gating**: `can(user, "customers", "update")` gates the status/last-contacted editors, the add-note form, and the document-upload form — all conditionally rendered.
- **Loading/error/empty states**: Page-level `loading` passed into `DataTable` (shows its skeleton); a separate `loading360` skeleton for the drawer; `Toast` errors for every failed call; explicit empty-state text for the table, notes, tasks, documents, and timeline sections.
- **Status**: **IMPLEMENTED** (real pagination/search/filter/export; the one gap versus Leads is no bulk action bar).

---

## 5. Tasks — `/tasks`

- **Purpose**: Personal/team task management with due dates, priorities, and links to leads/customers. File: `frontend/src/pages/Tasks.jsx` (132 lines, read in full).
- **Frontend files**: `pages/Tasks.jsx`, `components/shared/DataTable.jsx`.
- **Backend calls**: `GET /tasks` (loads the **entire** task list client-side, no server pagination), `GET /tasks/assignees`, `POST /tasks`, `PUT /tasks/:id`, `POST /tasks/:id/complete`, `DELETE /tasks/:id`.
- **Forms**: Task form — title, Assign-to (managers only), due date, priority (High/Medium/Low), related-to (internal/lead/customer + conditional name field), optional reminder datetime, notes/instructions.
- **Tables/lists**: `DataTable`, columns: Task/notes, Due date, Employee (managers only), Context, Priority badge, Status badge, row actions (edit/complete/delete icons). **No server pagination** — all tasks are fetched once and then **filtered entirely client-side** via `items.filter(...)` against a `filter` state (mine/open/today/upcoming/overdue/done) computed with local-date-key helpers. **Sorting**: none. Mobile card list duplicates.
- **Search**: **None** — no search box on this page at all.
- **Bulk actions**: **None** — no row selection.
- **Modals/dialogs**: None — the create/edit form is an inline `Card`, not a modal/drawer (uses `showForm` boolean toggling within the page flow).
- **Charts**: none.
- **Embedded AI**: none.
- **Permission/role gating**: `can(user, "tasks", "create"/"update"/"complete"/"delete")` throughout; `isManager = can(user, "tasks", "assign")` controls whether the "Assign to" field and "Employee" column appear, and whether the summary tile set includes "Team open" and the "Assigned to me" tab.
- **Loading/error/empty states**: `Toast` errors; "No tasks match this view." empty text; `window.confirm()` browser dialog used for delete confirmation (not a styled modal).
- **Status**: **IMPLEMENTED**, but **PARTIALLY IMPLEMENTED in a scalability sense** — task list has no server pagination or search, so it will not scale well with a large task volume (flagged as a real gap versus Leads/Customers which both do server-side paging).

---

## 6. Calendar — `/calendar`

- **Purpose**: Week/day agenda view of the same task data as the Tasks screen, with completion actions. File: `frontend/src/pages/Calendar.jsx` (88 lines, read in full).
- **Frontend files**: `pages/Calendar.jsx`.
- **Backend calls**: `GET /tasks/calendar?start=...&end=...` (range-scoped) and `GET /tasks` (full list, used only to compute summary metrics like overdue/today/upcoming/completed counts independent of the visible range).
- **Forms**: none (view-only + "Complete" action button per task card).
- **Tables/lists**: Not a table — a day/week grid of task cards; not paginated, not sortable (implicitly grouped by due date).
- **Search**: none.
- **Bulk actions**: none.
- **Modals/dialogs**: none.
- **Charts**: none.
- **Embedded AI**: none.
- **Permission/role gating**: `can(user, "tasks", "assign")` toggles page heading text and whether the assignee badge shows per task; `can(user, "tasks", "complete")` gates the Complete button.
- **Loading/error/empty states**: `Toast` on load failure; per-day "No open/completed tasks" empty state.
- **Status**: **IMPLEMENTED**.

---

## 7. AI chat — `/ai-chat`

This is one of the audit's focus areas — read in full (191 lines) alongside every endpoint it touches.

- **Purpose**: Conversational Q&A interface against live CRM data ("CRM data analyst"), with persistent multi-conversation history. File: `frontend/src/pages/AIChat.jsx`.
- **Frontend files**: `pages/AIChat.jsx`, `components/UI/Button.jsx`, `components/UI/Toast.jsx`.
- **Backend calls**: `GET /ai-chat/conversations` (list of past conversations for the sidebar), `GET /ai-chat/capabilities` (returns `{sources: [...], scope: "..."}` describing which CRM modules/records the assistant is allowed to see), `GET /ai-chat/history?conversation_id=` (messages for a selected conversation), `POST /ai-chat/ask` `{prompt, conversation_id}` (send a question; server returns the assistant turn plus a `conversation_id`).
- **Component structure** (verbatim from the file): a `ChatExchange` component renders one turn as `<article className="ai-exchange">` containing a `.ai-user-message` bubble and a `.ai-assistant-message` block. The assistant block is **not** plain text-only — it renders `data?.title`, the plain-text `item.response`, then **structured sections** (`data.sections` — each with a `title` and bullet `points`, falling back to `data.metrics` mapped into label:value strings if `sections`/`points` are absent), an **`AnswerTable`** component (`data.table` → a real `<table>` with `columns`/`rows` when the backend returns tabular data), optional `data.notes` chips, and a footer showing which CRM modules were used as sources (`data.sources`, mapped through a `sourceNames` dictionary: leads/customers/tasks/notifications/communications/campaigns/employees/workflows/ai_followups) plus a `data.scope` string (e.g. "Authorized records") and a timestamp.
- **Forms present**: single composer — a `<textarea>` (Enter to send, Shift+Enter for newline, 1000-char max) plus a send button; a starter-suggestion grid (4 canned prompts) shown only on a brand-new empty conversation.
- **Tables/lists**: The conversation-history sidebar (`ai-conversation-list`) is a real list backed by `GET /ai-chat/conversations`, clickable to switch context, plus a "New chat" action. Answer tables (`AnswerTable`) are dynamically rendered per-message based on backend response shape — not a fixed schema, whatever `columns`/`rows` the backend sends is what renders.
- **Search**: none (no search-within-chat or search-across-conversations feature).
- **Bulk actions**: none.
- **Modals/dialogs**: none — history is a slide-in sidebar (`historyOpen` state + backdrop button), not a modal.
- **Charts**: **None.** Despite recharts being used elsewhere in the app (Dashboard, Reports), AIChat renders **no charts** — only text, bullet sections, and plain HTML tables. Any "visualization" in an answer would have to come through as a text/table structure only.
- **Confirmation/approval prompts before actions**: **None found.** There is no action-taking capability in this component at all — see below.
- **CRUD/campaign/workflow actions from chat**: **Not possible.** The entire component only ever calls `GET` endpoints and one `POST /ai-chat/ask` that submits a question and receives an answer. There is no code path anywhere in this file that calls a leads/customers/campaigns/workflows mutation endpoint, no button labeled to trigger such an action, and no UI affordance for approving/executing a suggested action. **This is strictly read-only Q&A against CRM data** — the assistant can *describe* what's in the CRM (and cite sources/scope) but cannot change anything.
- **Conversation history persistence**: **Backend-persisted, not localStorage.** Conversations are identified by a server-issued `conversation_id`; the sidebar list, the per-conversation history, and even a brand-new message's resulting conversation id all come from API responses (`GET /ai-chat/conversations`, `GET /ai-chat/history`, and the `conversation_id` returned by `POST /ai-chat/ask`). No `localStorage`/`sessionStorage` calls exist in this file. Reloading the page would refetch from the backend, not from a browser cache.
- **Embedded AI**: This entire page *is* the AI feature — the "chat" is the product being audited here, not something embedded within a larger page.
- **Permission/role gating**: The composer (textarea + send button) is only rendered if `can(user, "ai_chat", "ask")` — a user with only `view` permission would see history/answers but not be able to ask new questions. Route-level gating: `PrivateRoute page="ai_chat"` in App.jsx.
- **Loading/error/empty states**: A dedicated "Loading conversation…" state while fetching history; an animated "Analyzing live CRM data…" state (three dots) while a question is in flight; a welcome/empty state with a headline and 4 suggested starter prompts when there's no active conversation; `Toast` for both "Could not load this conversation" and ask-failure errors (falls back to `error.response?.data?.message || "AI Chat could not answer"`).
- **Status**: **IMPLEMENTED as a read-only, backend-persisted Q&A chat with structured (sections/tables), source-cited answers.** It is explicitly **not** an agentic/action-taking assistant — no CRUD, no campaign/workflow triggers, no confirmation-before-action flow exists in the frontend code, because there is nothing to confirm: the component never attempts a mutating action.

---

## 8. AI follow-ups — `/ai-followups`

- **Purpose**: Operational workbench for the automated lead-nurture system — per-lead test/generate/send console plus a scheduler-run trigger and history log. File: `frontend/src/pages/AIFollowups.jsx` (183 lines, read in full).
- **Frontend files**: `pages/AIFollowups.jsx`, `components/UI/KpiCard.jsx`, `components/UI/Badge.jsx`.
- **Backend calls**: `GET /ai-followups/workbench` (bundles settings/metrics/leads/history in one payload), `POST /ai-followups/lead/:id/generate`, `POST /ai-followups/history/:id/send` `{message}`, `POST /ai-followups/run` `{limit: 25}` (batch-runs all due follow-ups).
- **Forms**: A lead-selector `<select>`, a message `<textarea>` pre-filled by "Generate," and two action buttons (Generate / Send). Not a create/edit form for records — it's an operate-on-a-lead console.
- **Tables/lists**: A "Lead queue" list (clickable rows, status badge) and a "Follow-up history" plain HTML `<table>` (Lead id, Channel, Status, Scheduled, Sent, Message, Open action) — **no pagination, no sorting, no filtering** on the history table; it renders the full array returned by the workbench endpoint as-is.
- **Search**: none.
- **Bulk actions**: The "Run scheduled follow-ups" button is effectively a bulk trigger (processes up to 25 due leads in one call) but there's no selection UI — it's a single global action, not multi-select.
- **Modals/dialogs**: none.
- **Charts**: none — 4 KPI cards (Ready Now / Due Today / Messages Sent / Failed) only.
- **Embedded AI**: Yes — this entire page is a manual test console for the AI follow-up generator (same underlying feature surfaced contextually inside the Leads drawer). Includes a self-refreshing "test mode" (if `data.settings.test_mode` is true, polls the workbench every 15s and shows a banner describing accelerated per-minute intervals for hot/warm/cold — clearly a developer/QA testing aid left in the product, worth flagging).
- **Permission/role gating**: `can(user, "ai_followups", "run"/"generate"/"send")` gates the respective buttons.
- **Loading/error/empty states**: `Toast` errors; "No active leads found." empty state for the queue; no top-level loading skeleton (the KPI cards would just show 0 until the first load resolves).
- **Status**: **IMPLEMENTED**, functioning as an internal/ops console rather than an end-user-polished screen (the test-mode banner referencing "Keep the backend running" reads like an internal QA tool that shipped into the product).

---

## 9. Workflows — `/workflows`

Focus area — read in full (264 lines).

- **Purpose**: Rule-based automation ("if lead status changes to X [and source is Y], then do Z") with a run-history log per rule.
- **Frontend files**: `pages/Workflows.jsx`, `components/shared/DataTable.jsx`, `components/UI/Modal.jsx`.
- **Backend calls**: `GET /workflows/` (list), `GET /workflows/assignable-users`, `GET /workflows/:id/runs`, `POST /workflows/` (create), `PUT /workflows/:id` (update), `DELETE /workflows/:id`, `POST /workflows/:id/toggle` (enable/disable).
- **Builder UI**: **Not a visual/drag-drop builder.** It is a single `Modal` containing a plain form: Name, Description, one trigger dropdown ("When status changes to" → one of a fixed status list), one condition dropdown ("Only if the source is" → one of a fixed source list), an Active/Disabled select, and a repeatable "Actions" list (add/remove rows) where each action row is a `<select>` of 4 fixed types (Assign to user / Create notification / Send WhatsApp / Send email) with type-specific sub-fields (user picker, notification title/body, WhatsApp/email template textarea). No canvas, no nodes/edges, no branching logic beyond one trigger + one optional condition + N linear actions.
- **Forms**: as above — this *is* the form.
- **Tables/lists**: Two `DataTable`s: (1) Rules list — Rule name, Trigger summary, Actions summary (joined labels), Active badge, Manage (toggle/edit/delete icons); clicking a row selects it. (2) Run history for the selected rule — Status badge, Lead id (raw `entity_id`, not resolved to a name), Detail, Time. **No pagination/sorting/filtering** on either table — both render the full array as returned.
- **Search**: none.
- **Bulk actions**: none.
- **"Launch"/"Activate" call**: The only lifecycle action is **Toggle** (`POST /workflows/:id/toggle`), which flips `is_active` — there is no separate "launch" step; a saved rule with `is_active: true` is presumably live immediately via `POST /workflows/`.
- **Modals/dialogs**: One `Modal` used for both create and edit (title changes based on `form.id`).
- **Charts**: none.
- **Embedded AI**: none — this is deterministic rule automation, not AI-driven.
- **Permission/role gating**: `can(user, "workflows", "manage")` gates the "New Rule" button and the Save button in the modal (though row-level toggle/edit/delete icons in the table are **not** individually gated by `can()` in the columns render — only the top-level "New Rule" and the modal's Save button check permission; this is a minor gating inconsistency worth a follow-up check against role config).
- **Loading/error/empty states**: `Toast` errors for load/save/delete/toggle failures; "No workflow rules configured." and "No runs yet."/"Select a rule to view runs." empty states; `confirm()` browser dialog for delete.
- **Status**: **IMPLEMENTED** as a simple form-based rule engine — **not** a visual workflow builder in any drag-drop/node-graph sense, despite the "Workflow automation" framing.

---

## 10. Campaigns — `/campaigns`

Focus area — read in full (26 lines, condensed single-return JSX).

- **Purpose**: Compose and send bulk WhatsApp/Email/Both outreach campaigns to a named audience segment, with basic sent/opened/reply tracking.
- **Frontend files**: `pages/Campaigns.jsx`, `components/shared/DataTable.jsx`, `components/UI/Modal.jsx`, `components/UI/KpiCard.jsx`.
- **Backend calls**: `GET /campaigns`, `POST /campaigns` `{...form, status}` (draft or immediately "sent"), `POST /campaigns/:id/send`.
- **Builder UI**: **Not a builder/wizard at all** — a single inline "Campaign Composer" card with: Name input, Channel select (WhatsApp/Email/Both), Audience select (fixed list: All leads/Hot/Warm/Cold leads/All customers — **not** a dynamic segment builder, just 5 hardcoded options), message body textarea (supports `{name}` token per the default text, though no token-help UI like Communication.jsx has), Save Draft button, Send Now button (permission-gated).
- **"Launch"/"Activate" call**: "Send Now" calls `save("sent")`, which does `POST /campaigns` then, if status is "sent", immediately chains `POST /campaigns/:id/send`. The standalone "Send" button in the table row for an existing draft calls `POST /campaigns/:id/send` directly. There is no scheduling, no approval step, no preview-before-send gate — it fires immediately.
- **Forms**: the composer described above; no separate edit form (existing campaigns are view-only via a details Modal, no edit).
- **Tables/lists**: `DataTable` — Name, Channel, Audience, Sent, Opened, Replies, Status badge, Actions (View/Send). **No pagination, sorting, search, or filtering** — full array rendered as-is.
- **Search**: none.
- **Bulk actions**: none (campaigns themselves are a bulk-send mechanism, but there's no multi-select over the campaign list).
- **Modals/dialogs**: A `Modal` triggered by "View" shows a read-only open-rate summary with a simple `<div>` meter bar (width % inline style) and Sent/Opened/Replies counts.
- **Charts**: **No recharts** — the 4 top-of-page `KpiCard`s (Campaigns Sent, Messages Sent, Open Rate, Leads Generated) are computed **client-side** by reducing the already-loaded `items` array (`items.reduce(...)`), not separate backend aggregate calls — real data, just derived in the browser rather than server-aggregated. The "meter" in the View modal is a plain styled div, not a chart library.
- **Embedded AI**: none.
- **Permission/role gating**: `can(user, "campaigns", "create")` gates the whole composer card's visibility; `can(user, "campaigns", "send")` gates both the "Send Now" button in the composer and the "Send" button in each table row.
- **Loading/error/empty states**: `Toast` for load failure only (`"Could not load campaigns"`); no explicit loading skeleton; `DataTable`'s built-in "No records found." would show if empty (no custom `empty` prop passed).
- **Status**: **IMPLEMENTED** as a minimal single-form composer + immediate-send action — explicitly **PROTOTYPE-leaning** on the audience-targeting side (5 hardcoded audience labels rather than a real segment/filter builder) and **not** a multi-step campaign wizard.

---

## 11. Communication — `/communication`

- **Purpose**: Direct single-customer or multi-customer WhatsApp messaging with delivery history. File: `frontend/src/pages/Communication.jsx` (169 lines, read in full).
- **Frontend files**: `pages/Communication.jsx`, `components/UI/Badge.jsx`, `components/UI/Card.jsx`.
- **Backend calls**: `GET /communication/customer-recipients`, `GET /communication/message-log?recipient_type=customer`, `POST /communication/quick-send` (single), `POST /communication/bulk-whatsapp` `{customer_ids, template_used, message_body}`.
- **Forms**: Single-send composer (utility-update template select + status-update textarea + live preview with token substitution) and Bulk composer (template select + textarea + token-help chips + preview using the first selected customer) — both are WhatsApp-only despite generic "Communication" naming (the UI itself is explicit: "Send WhatsApp messages to customers").
- **Tables/lists**: Recipient picker list (not a `DataTable`, a custom scrollable list) with client-side search/status filtering over the **already-loaded** `customers` array (`useMemo` filter on `search`/`status` against `customers` state) — this is a **client-side filter of already-fetched data**, not a fresh backend query per keystroke (contrast with Leads/Customers, which hit the backend for filtering). Note: recipients are capped — `GET /communication/customer-recipients` response includes a `limited` flag and the UI shows "Showing first 200" when true, meaning the client-side search only searches within the first 200 loaded, not the true full customer base, for large tenants. History/delivery log list (not paginated — renders full `logs` array).
- **Search**: **Client-side only**, over an already-loaded (and potentially truncated-to-200) dataset — flagged as a real limitation.
- **Bulk actions**: **Real** — "Select shown"/"Clear shown" toggler, per-row checkboxes, selected-count badge, bulk send to N customers via one `POST /communication/bulk-whatsapp` call with a summary toast (sent/skipped/failed counts).
- **Modals/dialogs**: none (single/bulk are tabs within the page, not modals).
- **Charts**: none — 4 summary `Card`s (Available customers, Selected for bulk, Recently sent, Needs attention) computed from loaded data, no recharts.
- **Embedded AI**: none.
- **Permission/role gating**: `can(user, "communication", "send")` gates the entire single/bulk composer UI (the mode tabs plus their content) — the delivery-history card is still visible without that permission.
- **Loading/error/empty states**: `CommunicationListSkeleton` and a `skeleton table-skeleton` div for the log while loading; `Toast` for every failure path with backend message fallback; explicit "No customers match this view." and "No customer WhatsApp messages have been sent yet." empty states.
- **Status**: **IMPLEMENTED**, with a caveat: **PARTIALLY IMPLEMENTED at scale** — recipient list/search is client-side over a possibly-truncated (200-row) dataset rather than real backend search.

---

## 12. WhatsApp messages — `/communication/whatsapp`

- **Purpose**: Read-only viewer for a separate WhatsApp bot's stored conversation history (distinct from the Communication page's send log) — browse contacts, read chat transcripts grouped by day, view AI-generated conversation summaries, and trigger a lead-sync. File: `frontend/src/pages/WhatsAppMessages.jsx` (146 lines, read in full).
- **Frontend files**: `pages/WhatsAppMessages.jsx`, `components/UI/Badge.jsx`, `components/UI/Toast.jsx`.
- **Backend calls**: `GET /communication/whatsapp-sessions`, `GET /communication/whatsapp-history/:phone`, `POST /communication/sync-whatsapp-leads`.
- **Forms**: none (no send capability on this screen at all — purely a reader).
- **Tables/lists**: Contact/conversation list (client-side deduplicated/consolidated from raw session rows via `consolidateSessions()`), filtered **client-side** by a search box (`useMemo` filter over the already-loaded `sessions` array by name/phone/last message text) — again client-side filtering of loaded data, not backend search. Chat transcript is grouped by day (`groupedMessages` via `reduce`), rendered as message bubbles per role (user/bot), parsed from a `[User/Bot HH:MM]` text format server-side (explicit empty-state text acknowledges unparseable formats: "This database conversation does not contain messages in the supported [User/Bot HH:MM] format.").
- **Search**: **Client-side only**, over the loaded session list.
- **Bulk actions**: none.
- **Modals/dialogs**: none (a `<details>`/`<summary>` disclosure for AI conversation summaries, not a modal).
- **Charts**: none.
- **Embedded AI**: Displays pre-computed **AI conversation summaries** (`history.summaries[]`, presumably generated server-side/by the bot) in a collapsible section — read-only surfacing, no in-page AI trigger.
- **Permission/role gating**: Route-level only (`PrivateRoute page="whatsapp_messages"`, with a special-cased `can()` rule in `permissions.js` allowing either `whatsapp_messages.view` or `communication.view`) — no in-page action gating since there are no mutating actions besides the sync button, which has no `can()` check at all (any user who can view this page can trigger `POST /communication/sync-whatsapp-leads`).
- **Loading/error/empty states**: `ConversationSkeleton`/`ChatSkeleton` loading placeholders; `Toast` for load failures and for any `data.error` field returned inline by the backend (both sessions and history responses are checked for an `error` field even on HTTP success — suggesting the backend can return 200-with-error-payload for this integration); explicit empty states for no conversations and no parsed messages.
- **Status**: **IMPLEMENTED** as a read-only viewer; the "sync to leads" action is functional but ungated by permissions (minor gap).

---

## 13. Reports — `/reports`

- **Purpose**: Deeper, period-filterable version of the Dashboard — conversion, source quality, loss reasons, lead aging, per-salesperson accountability table, CSV export. File: `frontend/src/pages/Reports.jsx` (135 lines, read in full).
- **Frontend files**: `pages/Reports.jsx`, `components/shared/DataTable.jsx`, `components/UI/KpiCard.jsx`, `components/UI/Card.jsx`.
- **Backend calls**: `GET /reports/owner-report?period=30|90|180|365|all`, `GET /reports/export?period=...` (CSV blob download).
- **Forms**: none (period selector buttons only).
- **Tables/lists**: Two `DataTable`s — Source quality (Source/Leads/Won/Lost/Conversion, no pagination/sort) and Team accountability (Employee/Assigned/Contacted/Qualified/Won/Lost/Conversion/Avg days/Stale/Never contacted/Overdue tasks — a genuinely rich per-employee table), both rendering full arrays from the single report payload, no pagination/sorting/filtering built in (relies on backend to have already limited/aggregated). "Owner Actions" priority list and Lead-aging grid are link-lists, not tables.
- **Search**: none.
- **Bulk actions**: none.
- **Modals/dialogs**: none.
- **Charts**: **recharts** — a LineChart ("Lead movement": leads/won/lost by month) and a BarChart ("Business-line performance": leads/won/lost by category), both fed from `data.trend`/`data.categories` in the single report payload — real data, no mock values found.
- **Embedded AI**: none.
- **Permission/role gating**: **None on this page** — no `can()` calls at all in `Reports.jsx`; access is controlled purely at the route level (`PrivateRoute page="reports"`), meaning any user who can view Reports sees every KPI/chart/table with no finer-grained per-widget permission.
- **Loading/error/empty states**: Full-page loading card and full-page error card with retry (mirrors Dashboard's pattern) for the initial load; an inline retry banner (`report-inline-error`) for subsequent period-switch failures that doesn't blank the already-rendered report. CSV export has its own `exporting` loading state and error message.
- **Status**: **IMPLEMENTED**.

---

## 14. Employees — `/employees`

- **Purpose**: User/role/permission administration — team roster, create-employee flow, and a custom-role builder with per-page/per-action permission checkboxes. File: `frontend/src/pages/Employees.jsx` (141 lines, read in full).
- **Frontend files**: `pages/Employees.jsx`, `components/UI/Badge.jsx`, `components/UI/Modal.jsx`, `components/UI/Card.jsx`.
- **Backend calls**: `GET /employees`, `GET /employees/roles`, `POST /employees` (create, returns a generated `login_id`), `PUT /employees/:id` (edit access), `DELETE /employees/:id`, `POST /employees/roles` (create custom role), `PUT /employees/roles/:key` (update role permissions — special-cased payload shape for the built-in `admin`/`staff` roles, which can only have their `permissions` updated, not label/description/template).
- **Forms**: (1) Create-employee form — name, phone, email, role select (scoped to `assignableRoles`, non-admins can only assign the "staff" role), department, branch, password + confirm password (client-side match check before submit, min length 8, show/hide toggles). (2) Edit-employee modal — name, phone, role (disabled if editing self or non-admin), department, branch, Active/Inactive toggle (disabled for self). (3) Role create/configure modal — name/description/"start from" template select (for new custom roles; hidden for the two system roles admin/staff), then a full permission matrix (`pages × actions` checkboxes) with an "Allow all" shortcut per page section.
- **Tables/lists**: Employee roster as a **card grid**, not a `DataTable` (`TeamGrid`) — no pagination/search/sort/filter of any kind, renders the full `items` array. Role library also a card grid (`RolesWorkspace`), same — no paging/search.
- **Search**: **None** — no search box anywhere on this page.
- **Bulk actions**: none.
- **Modals/dialogs**: Edit-employee `Modal`, Role create/configure `Modal`.
- **Charts**: none — 4 summary `Card`s (Total/Active/Inactive users, Custom roles count).
- **Embedded AI**: none.
- **Permission/role gating**: Heavy and specific: `can(user,"employees","create"/"update"/"delete")` gate the respective tab/buttons; `isAdministrator = user.permission_role==="admin" || user.role==="admin"` gates the entire "roles" tab and restricts assignable roles for non-admins to just "staff"; self-edit protections (`editingSelf`) disable role-change and the active/inactive toggle when editing your own account; delete button is disabled for your own account with an explicit tooltip; the built-in `admin` role is protected from having its permissions edited via the same UI (`RoleForm`'s `system` flag hides name/description/template fields for `admin`/`staff`, though checkboxes remain editable for `staff`, not for `admin` per the Settings.jsx-equivalent logic — note the Employees role-edit modal doesn't appear to explicitly disable admin's checkboxes the way Settings.jsx's permission tab does, which is a possible inconsistency worth backend cross-check since the PUT payload logic treats admin/staff specially either way).
- **Loading/error/empty states**: `Toast` for every failure; "No CRM users have been added." empty state; a dismissible "Login ID created" banner shown after successful employee creation (this is the mechanism by which a new employee's login is communicated — no email-invite flow was found, the admin is expected to relay it manually).
- **Status**: **IMPLEMENTED** — this doubles as both the "team management" and "roles/permissions management" surface referenced in the audit's Settings question (see Settings breakdown below for the split between the two).

---

## 15. Settings — `/settings`

Focus area — read in full (425 lines).

- **Purpose**: Company profile, third-party integration credentials, lead-option taxonomy management, AI follow-up policy configuration, and (conditionally) role permission editing.
- **Frontend files**: `pages/Settings.jsx`, `components/UI/Badge.jsx`, `components/UI/Card.jsx`.
- **Backend calls**: `GET /settings/company`, `GET /settings/integrations`, `GET /settings/permissions` (only if `can(user,"settings","manage")`), `PUT /settings/company` (used for 3 different field subsets: company profile, lead options, AI policy — same endpoint, different payload keys), `PUT /settings/integrations` `{provider, ...fields}`, `PUT /settings/permissions/:role` `{permissions}`.
- **Four tabs, broken down exactly as requested**:
  1. **"Company & Integrations"** (`integrations` tab):
     - *Company Profile* sub-card: company_name, tagline, website, email, phone, city, **gst_number** (India-specific tax ID — confirms this is built for an Indian SMB/education-and-services business, consistent with "en-IN" locale formatting used throughout the app). This is the closest thing to an "organization profile" in the product — **there is no logo upload, no brand-color picker, no custom domain field** (the logo shown in Sidebar/Login is a static asset at `assets/digidara-company-logo.png`, not configurable from this UI).
     - *WhatsApp Business* integration card: Meta phone number ID + access token (secret field, write-only — shows "Configured — enter only to replace" placeholder, never redisplays the saved secret).
     - *Gmail* integration card: sender address + app password (same write-only secret pattern).
     - *Google Reviews* integration card: review URL + place ID + Places API key (same write-only secret pattern).
     - **No billing/payment integration** (no Stripe/Razorpay/payment-gateway settings anywhere).
  2. **"Lead Options"** (`options` tab): three managed lists — Courses, Internships, Client Projects — each a simple add/remove tag editor backed by newline-joined strings in the company record (`course_name_options`, `internship_name_options`, `business_service_options`). This directly feeds the dropdowns used on the Leads form.
  3. **"AI Follow-ups"** (`ai_followups` tab): a master enable/disable switch, per-temperature cadence (hot/warm/cold day intervals), business-hours window (start/end time pickers), working-days picker (Mon–Sun toggles), safety limits (max follow-up count, stop-after-N-no-response), preferred channel (WhatsApp/Email), and an **AI model name text field** (free-text input, default value `llama3-8b-8192` — implying a Groq-hosted Llama 3 model is the backend's LLM, though this is a plain text box so the frontend has no model picker/validation, just passes whatever string is typed straight to the backend).
  4. **"Permissions"** (`permissions` tab, gated by `mayManage = can(user,"settings","manage")`): role selector sidebar (shows user counts, Protected/Active/Inactive badges) + a permission-page-list identical in shape to the Employees role editor (page × action checkboxes), with the `admin` role fully locked/read-only ("Administrator permissions cannot be reduced from this screen or through the API" notice) and a save button per role. **This duplicates/overlaps the Employees page's Roles tab** — both editing surfaces exist and appear to hit similar-shaped endpoints (`PUT /employees/roles/:key` on Employees vs `PUT /settings/permissions/:role` here); whether these are the same backend resource or two diverging permission stores is a backend-audit question worth flagging explicitly, since having two separate frontend screens both claiming to edit "role permissions" against seemingly different endpoints is a notable architectural smell.
- **Billing/subscription/plan**: **CONFIRMED ABSENT.** No tab, no field, no mention anywhere in this file (or the repo-wide grep) of billing, subscription, plan, invoice, or payment.
- **Branding**: **Effectively absent** beyond the company text fields — no logo upload, no color theme customization tied to the org (the light/dark theme toggle in Topbar/Login is a *personal* UI preference stored in `localStorage`, not an org branding setting).
- **Team/user management**: Lives on the separate **Employees** page, not Settings — Settings' scope is company/integrations/lead-taxonomy/AI-policy/permissions, while Employees owns roster CRUD + role library CRUD. This split is a legitimate, if slightly redundant (see Permissions tab note above), design choice.
- **Forms**: as described per tab above.
- **Tables/lists**: none (all tab content is cards/forms, not tables).
- **Search**: none.
- **Bulk actions**: none.
- **Modals/dialogs**: none — everything is inline within tabs.
- **Charts**: none.
- **Embedded AI**: none directly (the AI Follow-ups tab *configures* AI behavior but has no AI call itself).
- **Permission/role gating**: `mayUpdate = can(user,"settings","update")` gates every Save button and editable field across the Company/Integrations/Options/AI tabs (fields still render but Save is hidden without permission — forms are not disabled/read-only for view-only users, just missing a way to persist changes, which is a minor UX inconsistency); `mayManage = can(user,"settings","manage")` gates the entire Permissions tab's visibility.
- **Loading/error/empty states**: `Toast` for every failed load/save with backend-message fallback; no explicit skeleton loading state (form fields just render empty/default until the `GET` calls resolve).
- **Status**: **IMPLEMENTED** for its stated scope (company profile, integrations, lead taxonomy, AI policy, permissions) — **CONFIRMED: no billing/subscription/plan management, no branding beyond text fields, no multi-tenant/organization-creation capability anywhere in this screen.**

---

## Cross-cutting findings

### Multi-tenant / organization / billing UI
Repo-wide case-insensitive grep across `frontend/src/**` for `stripe|razorpay|checkout|pricing|\bplan\b|subscription|upgrade|billing` → **zero matches**. Separate grep for `super.?admin|tenant|workspace.?create|create.?organization|create.?org\b` → **zero matches**. The only `admin` references found (`Sidebar.jsx`, `AuthContext.jsx`, `Dashboard.jsx`, `Employees.jsx`, `Login.jsx`, `Settings.jsx`, `permissions.js`) are all instances of the ordinary `role === "admin"` / "Administrator" CRM role, not a super-admin or tenant-management surface. **Confirmed: this frontend has no pricing page, no checkout/payment flow, no plan/subscription concept, and no multi-tenant or super-admin screen of any kind — it is a single-organization, pre-provisioned CRM.**

### Signup/onboarding
Confirmed absent — `Login.jsx` is a login-only form (with OTP 2FA); there is no registration form, no "create your company" step, no onboarding wizard anywhere in `frontend/src`.

### Design-system-wide observations relevant to every screen above
- `components/shared/DataTable.jsx` (used by Leads, Customers, Tasks, Workflows×2, Reports×2, AIFollowups indirectly via a hand-rolled table) is a **bare renderer only** — no built-in sorting, filtering, or pagination; every screen that has real pagination/filtering/sorting implements it itself against the backend (Leads, Customers do this well; Tasks, Workflows, Reports, Employees, Campaigns do not — they render whatever array the single backend call returned, with no further page-side capability).
- No dedicated notifications page exists (`/notifications` redirects to `/dashboard`); all notification UI lives in `Topbar.jsx`'s bell dropdown, backed by real endpoints (`GET /notifications`, `POST /notifications/read-all`, `POST /notifications/:id/read`).
- Global search (`Topbar.jsx`) is real backend search (`GET /search?q=`), debounced 220ms, distinct from the several screens noted above that do client-side filtering of already-loaded arrays (Communication's recipient picker, WhatsAppMessages' conversation list) — worth remembering these are two different "search" implementations across the app, not a single consistent pattern.
- Every page consistently uses the `Toast` component for error surfacing and generally falls back to `error.response?.data?.message`, so screens degrade gracefully to a toast rather than crashing — combined with the app-wide `AppErrorBoundary` in `App.jsx`, the app has decent resilience to individual API failures, though several screens (Tasks, Workflows, Reports' two tables, Employees, Campaigns) have no loading skeleton at all for their primary list, only for the initial page-level fetch.
- `permissions.js`'s `can()` function does a straightforward `user.permissions[page][action]` boolean lookup with one special case (`whatsapp_messages` view falls back to `communication.view`) — there is no wildcard/hierarchical permission logic, and it silently returns `false` (not an error) for any unrecognized page/action, so a typo'd permission check would just hide a feature rather than throw.
