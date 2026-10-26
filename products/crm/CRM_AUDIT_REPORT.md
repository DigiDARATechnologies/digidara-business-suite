# DigiDARA CRM Product and Usability Audit

**Audit date:** 24 October 2026

**Perspective:** A non-technical small or medium business owner who has purchased the CRM

**Scope:** Tenant CRM navigation, leads, customers, tasks, communications, automation, reports, employees, connected products, settings, and onboarding
**Primary objective:** Make the CRM easier to understand without removing working business logic or weakening tenant isolation, permissions, integrations, or historical data.

## Executive summary

DigiDARA is a capable CRM with strong lead management, customer records, task execution, communication, automation, reporting, role-based access, and tenant separation. The product does not mainly suffer from missing features. Its biggest usability risk is that closely related features are presented as separate products.

A non-technical buyer is likely to ask:

- Where should I go first after logging in?
- What is the difference between Customer Communication, WhatsApp Messages, Lead Campaigns, AI Follow-ups, and Workflows?
- Why are integrations available through both Connected Products and Settings?
- Is the Calendar different from Tasks?
- Which reports matter to me today?

The recommended direction is **progressive disclosure**: keep the advanced functionality, but show a smaller number of clear workspaces. Advanced controls should appear only when a user needs them or has permission to use them.

### Overall assessment

| Area | Assessment | Main concern |
|---|---|---|
| Core CRM capability | Strong | Broad coverage for leads, customers and team execution |
| Tenant safety | Strong | Must remain enforced in every query and report |
| Navigation clarity | Needs simplification | Related tools appear as separate destinations |
| Non-technical usability | Moderate | Several labels describe system concepts instead of user goals |
| Reporting | Improving | Graph-first tenant reports are now easier to understand |
| Mobile and responsive use | Good foundation | Dense administration and automation screens still require careful testing |
| Feature removal risk | High | Features should be merged or hidden before any backend deletion |

## What has already been improved

These recommendations have already been implemented in the current working version:

1. **Reports were changed to a graph-first layout.** Reports now organize lead, customer, team, service, conversion, and performer information into understandable sections using tenant-scoped data.
2. **The Leads page became user-customizable.** A tenant user can enter Edit Page mode, hide unnecessary quick-filter fields, and restore them later. Table and Pipeline remain fixed.
3. **Calendar was removed as a separate sidebar item.** Calendar is now a view inside Tasks: `Tasks → List | Calendar`. The old `/calendar` address redirects safely and existing permissions remain protected.
4. **Connected Products was moved into Settings.** Voice AI and Automation connection status, secure code generation, and disconnect controls now appear in `Settings → Company & Integrations`. The separate sidebar item is removed, while the existing Connected Products route is preserved for compatibility.

## Non-technical buyer experience

### What feels easy

- Leads and Customers are familiar business terms.
- The lead pipeline visually explains progress.
- Task status, due dates, and completion are understandable.
- Reports can answer owner-level questions without requiring spreadsheet knowledge.
- Role-aware navigation reduces features for users without access.

### What feels difficult

#### 1. Too many communication destinations

The sidebar includes Customer Communication, WhatsApp Messages, Lead Campaigns, and AI Follow-ups. A buyer may not know which page should be used to send one message, view a reply, contact many people, or automate a follow-up.

**Recommended information model:**

```text
Communication
├── Inbox / Conversations
├── Send message
├── Campaigns
└── Automated follow-ups
```

This does not require deleting the existing APIs. It requires one parent workspace or clearer navigation labels.

#### 2. Connected Products and Settings overlap

A buyer expects integrations to have one home. Having Connected Products in the sidebar and integration settings inside Settings creates uncertainty about where configuration is saved.

**Recommendation:** Make `Settings → Integrations` the permanent configuration location. Connected Products may become a visual integration catalogue inside that tab instead of a separate sidebar page.

#### 3. Automation terminology is difficult

Workflows and AI Follow-ups are meaningful to technical users, but a non-technical owner may not understand the difference.

**Recommendation:** Use one Automation workspace with two clear tabs:

```text
Automation
├── Follow-up automation
└── Workflow rules
```

Keep the underlying engines separate. The change should only simplify discovery and navigation.

#### 4. Administration items appear beside daily work

Reports, Employees, Connected Products, and Settings are placed together under Administration even though Reports is a daily management tool and Connected Products is setup work.

**Recommendation:**

- Put Reports under **Insights**.
- Keep Employees and Settings under **Administration**.
- Move integrations into Settings.
- Show Super Admin only to platform operators, as the application already does.

#### 5. Some pages expose system language

Terms such as sync source, webhook, rescore, workflow rule, automation channel, and connected source can confuse first-time buyers.

**Recommendation:** Use plain-language primary labels and preserve the technical term as helper text. Example: `Import leads from connected apps` with `Sync connected sources` as supporting text.

## Feature-by-feature audit

| Feature | Keep, merge, or simplify | Buyer difficulty | Recommendation | Priority |
|---|---|---|---|---|
| Dashboard | Keep and simplify | Too many equal-priority insights can hide today's work | Lead with “Needs attention today,” then business performance | High |
| Leads | Keep | Many filters and sync actions can look complex | Keep Edit Page customization; group import and sync actions under one menu | High |
| Lead Table and Pipeline | Keep both | Users may not understand when to use each | Keep the fixed `Table | Pipeline` switch with one-line descriptions | Medium |
| Customers | Keep | Customer record actions can become dense | Keep a simple Customer 360 summary and place history in tabs | Medium |
| Tasks | Keep | Previously duplicated by Calendar | Use `List | Calendar`; already implemented | Completed |
| Calendar sidebar page | Merge | Same records and due dates as Tasks | Remove sidebar item and retain compatibility redirect | Completed |
| Customer Communication | Keep but rename | Name is broad and overlaps other communication pages | Rename to `Send messages` or place under Communication | High |
| WhatsApp Messages | Keep but rename | Users may mistake it for the sending page | Rename to `WhatsApp inbox` or `Conversations` | High |
| Lead Campaigns | Keep but group | Overlaps communication in the buyer's mind | Place under Communication as `Campaigns` | Medium |
| AI Follow-ups | Keep but group | Difference from Workflows is unclear | Place under Automation as `Follow-up automation` | Medium |
| Workflows | Keep for advanced plans | Rule building can overwhelm small teams | Hide behind Automation and show templates before a blank rule builder | Medium |
| AI Chat | Keep | Users may not know what questions are safe or useful | Add business-question starters and always show data period/scope | Medium |
| Reports | Keep | Traditional tables are difficult for owners | Continue graph-first, tenant-scoped reporting | Completed / ongoing |
| Employees | Keep | Role configuration is high-risk and technical | Separate People from Permissions and add plain-language role summaries | High |
| Connected Products | Merge | Duplicates Settings integration discovery | Use `Settings → Company & Integrations`; separate sidebar entry removed | Completed |
| Settings | Keep and reorganize | A large settings area is difficult to scan | Organize into Company, Leads, Integrations, Access, Billing, and Advanced | High |
| Super Admin | Keep internal only | Not relevant to tenant users | Continue hiding it from all non-platform users | Existing safeguard |
| Help Center | Keep | Help can describe outdated navigation after UI changes | Update articles alongside every navigation change | Ongoing |

## Features that appear unnecessary as separate sidebar items

The following features are useful, but do not need independent primary navigation entries:

1. **Calendar** — merge into Tasks. **Completed.**
2. **Connected Products** — merge into Settings → Integrations. **Completed in navigation.**
3. **AI Follow-ups** — place inside an Automation workspace.
4. **Lead Campaigns** — place inside a Communication workspace.
5. **WhatsApp Messages** — keep the feature but present it as the Inbox/Conversations view of Communication.

Removing a sidebar entry is not the same as deleting the feature. Existing deep links should redirect, permission checks must remain active, and backend routes should remain compatible until usage data confirms they can be retired.

## Recommended target navigation

```text
Main
└── Dashboard

CRM
├── Leads
├── Customers
└── Tasks
    ├── List
    └── Calendar

Communication
├── Conversations
├── Send messages
├── Campaigns
└── Automated follow-ups

Insights
├── Reports
└── AI assistant

Automation
└── Workflow rules

Administration
├── Employees
└── Settings
    ├── Company
    ├── Lead setup
    ├── Integrations
    ├── Access
    ├── Billing
    └── Advanced
```

The actual visible navigation must continue to depend on tenant plan, role, and page permissions.

## Reports audit

The owner should understand reports without knowing CRM terminology. The recommended report tabs are:

1. **Leads** — new leads, source quality, current stages, aging, and loss reasons.
2. **Customers** — conversions, active relationships, follow-up risk, and customer categories.
3. **Team** — assigned leads, won leads, completed tasks, overdue work, and conversion.
4. **Services** — enquiries and conversions by service, course, internship, or project type.
5. **Conversion** — lead funnel, conversion rate, loss rate, and average time to win.
6. **Best performer** — a transparent result based on conversions, completed work, and speed.

### Reporting safeguards

- Every query must be scoped by the authenticated tenant on the backend.
- Filters must never rely only on frontend tenant identifiers.
- Deleted or newly added tenant configurations should update report labels automatically.
- Empty states should explain what data is required instead of displaying broken charts.
- Percentages must show their denominator or supporting count.
- “Best performer” must explain the calculation and should not rank staff using hidden criteria.
- Date ranges and timezone must be visible.

## Recommended implementation order

### Phase 1 — Reduce immediate confusion

1. Merge Calendar into Tasks. **Completed.**
2. Keep the Leads Edit Page experience and validate it for every tenant role. **Completed, validation ongoing.**
3. Rename Customer Communication to `Send messages`.
4. Rename WhatsApp Messages to `Conversations` or `WhatsApp inbox`.
5. Move Connected Products into Settings → Integrations. **Completed in navigation.**
<!--  -->
<!--  -->### Phase 2 — Group related work

1. Create the Communication parent workspace.
2. Create the Automation parent workspace.
3. Move Campaigns and AI Follow-ups into those workspaces without changing backend routes initially.
4. Update global search, Help Center, onboarding, and dashboard deep links.

### Phase 3 — Simplify setup and administration

1. Reorganize Settings into task-based groups.
2. Add plain-language permission summaries.
3. Add setup progress for company details, employees, lead sources, and integrations.
4. Place advanced technical controls behind an Advanced section.

### Phase 4 — Measure before further removal

1. Measure page visits, abandoned forms, failed actions, and support questions.
2. Interview tenant owners and staff separately.
3. Remove compatibility routes only after confirming they are no longer used.

## “Do not break” checklist

Every navigation or page consolidation should preserve:

- Tenant isolation in database queries and reports.
- Existing role and action permissions.
- Plan-based feature access.
- Saved URLs through redirects where practical.
- Task, calendar, campaign, message, and automation history.
- Webhook and integration endpoints.
- Existing saved filters and tenant customization.
- Desktop, tablet, and mobile usability.
- Keyboard focus, accessible labels, and readable empty states.
- Backend compatibility until a separate migration explicitly removes it.

## Acceptance criteria for future simplification work

A simplification is complete only when:

1. A first-time user can identify where to perform the task without training.
2. The old destination has a safe redirect or compatibility path.
3. Tenant and permission tests pass.
4. Existing data and history remain available.
5. Global search, dashboard links, onboarding, and Help Center point to the new location.
6. Desktop and mobile layouts are verified.
7. The production frontend build passes.

## Final recommendation

Do not remove major CRM capabilities at this stage. Reduce the number of visible destinations and organize them around four user goals:

1. **Find and convert leads.**
2. **Serve customers and communicate.**
3. **Assign and complete work.**
4. **Understand performance and configure the business.**

This approach makes DigiDARA feel smaller and easier without making the product less capable.
