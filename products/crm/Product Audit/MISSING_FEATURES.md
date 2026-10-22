# DigiDARA AI Powered CRM — Missing / Incomplete Functionality

Consolidated from all other audit files. Organized as: **Fake/misleading** (looks done, isn't) →
**Broken/dead** (exists in code, unreachable) → **Absent** (never built), then by
Critical/High/Medium/Low priority per the audit brief's Step 40 structure.

---

## Fake or misleading functionality (highest priority — actively misrepresents state to users)

1. **Campaign "send" never sends anything.** `routes/campaigns.py::send()` inserts `MessageLog`
   rows and fabricates `opened_count`/`reply_count` as fixed 42%/12% of sent count — no
   WhatsApp/Email API is ever called. A business owner using this feature believes messages went
   out and were opened/replied to at a specific rate; none of that happened.
   *(SECURITY_AUDIT #6, API_INVENTORY §campaigns)*
2. **Campaign scheduling is inert.** `scheduled_at` is stored but nothing in the codebase ever
   reads it back to fire a scheduled campaign. *(BACKEND_RAW_NOTES §3)*
3. **Customer "AI summary" is not AI.** `customer_360`'s `ai_summary` field is deterministic
   Python string templating over DB fields — no LLM call. *(API_INVENTORY cross-cutting note)*
4. **AI follow-up analytics are hardcoded zeros.** `response_rate`,
   `conversion_rate_after_followup`, `average_time_to_conversion_days` are literal `0`, never
   computed from `AIFollowUpHistory`. *(API_INVENTORY §ai_followups)*
5. **Task-assignment WhatsApp notification is dead code that never fires.** A complete
   message-builder (`task_assignment_message()`) exists but its only call site is unreachable
   code after a `return` statement — only an in-app `Notification` is ever created.
   *(API_INVENTORY §tasks)*

## Broken / dead code (built but unreachable)

6. **Education module (courses/batches/students) is fully coded but 404s on every route.** The
   blueprint is never registered in `app.py`, and even if it were, the `"education"` permission
   page key doesn't exist, so every route would be denied anyway. Real models, real seed data,
   zero reachable HTTP surface. *(API_INVENTORY §education, DATABASE_INVENTORY)*
7. **Global search's student/education branch silently returns nothing** for the same
   missing-permission-key reason, for every user including admins. *(API_INVENTORY §search)*
8. **`support_tickets`/`ticket_history`/`projects`/`program_enrollments` tables are pure schema
   debris** from a removed feature — no model, no route, confirmed by a `"# Support tickets
   removed"` comment in `seed.py`. *(DATABASE_INVENTORY)*
9. **`users.otp_secret` column is declared and never used** anywhere — leftover from an
   abandoned TOTP-style design; actual OTP uses a separate table. *(BACKEND_RAW_NOTES §1)*

## Absent — SaaS layer (Critical for selling to real customers)

10. **No multi-tenancy at all** — no tenant/organization/workspace entity, no tenant column on
    any of 25 models. A single deployment serves exactly one business.
11. **No self-service signup or organization-creation flow** anywhere in the frontend or backend.
12. **No subscription/plan/billing system** — no Stripe/Razorpay/any payment provider, no plan
    entity, no invoice/checkout/payment-webhook code.
13. **No usage limits or feature gating tied to a plan** — only fixed operational caps
    (chat-history retention, 200-recipient bulk-send cap) unrelated to monetization.
14. **No onboarding wizard** (industry selection, pipeline setup, integration setup, trial
    activation) — post-login the app goes straight to Dashboard.
15. **No forgot-password / self-service account recovery flow.**
16. **No email-invite flow for new team members** — credentials are relayed manually by an admin
    after creation.
17. **No platform-operator ("super admin") panel** — the only admin concept is the ordinary
    in-tenant CRM admin role.
18. **No production infrastructure**: no Dockerfile/docker-compose, no CI/CD pipeline, no
    monitoring/error-tracking (Sentry-class tool), no background job queue (Celery/RQ), no
    caching layer (Redis), no object storage (S3-class), no API rate limiting.

## Absent — Traditional CRM (High priority for feature parity)

19. **No distinct Deal/Opportunity entity or true sales pipeline object** — `deal_value` is a
    plain field on `Lead`; there is no separate opportunity that can exist alongside a contact
    without being the same row as the lead.
20. **No SMS capability** of any kind.
21. **No voice/calling capability** of any kind (no outbound/inbound calls, no recordings, no
    transcripts, no AI voice agents).
22. **No calendar sync** (Google Calendar/Outlook) — "meeting invites" are just WhatsApp/Email
    messages with a location string, not real calendar events.
23. **No customer-service/ticketing system** (schema exists but is dead, see #8).
24. **No knowledge base / self-service help center** on the CRM side.
25. **No A/B testing, drip/nurture sequencing, or dynamic audience/segment builder for
    campaigns** — audience targeting is 5 hardcoded labels.
26. **No email/campaign open or click tracking** (moot in any case since sends aren't real).
27. **No visual/drag-drop workflow builder** — Workflows is a single linear form (one trigger +
    one condition + N actions), not a canvas.
28. **No time-based/recurring workflow triggers** — the only trigger type is
    `lead.status_changed`; `task`-entity workflows are schema-legal but have no execution path.
29. **No custom fields mechanism** — the data model is fixed; users cannot add their own fields
    to leads/customers.
30. **No bulk import** of leads/customers (only integration-driven ingestion exists; no
    CSV-upload-to-create-many-records feature was found).
31. **No table column sorting anywhere** — confirmed absent on every screen with a `DataTable`.
32. **No server-side pagination on Tasks, Workflows, Campaigns, Employees, or the two Reports
    tables** — these render the full result array client-side, a scalability gap as data grows.

## Absent — AI CRM Workspace (Critical for the product's stated AI-native positioning)

33. **The AI cannot create, update, or delete any CRM record.**
34. **The AI cannot create, modify, schedule, or launch a campaign.**
35. **The AI cannot create or modify a workflow.**
36. **The AI cannot send email, WhatsApp, SMS, or initiate a call from a conversational
    instruction** (a separate, narrower system can autonomously send pre-scoped lead follow-up
    nudges — not a general "send this message" chat capability).
37. **The AI cannot modify settings or navigate the user to another screen.**
38. **The AI cannot execute a multi-step plan** — one tool call per user turn, no chaining.
39. **The AI cannot render interactive charts or CRM record cards in-chat** — text, bullets, and
    plain HTML tables only.
40. **No approval/confirmation UI exists for AI-initiated actions** — a direct consequence of
    #33-37 (there's almost nothing to confirm), but also means the one place autonomy *does*
    exist (AI follow-up auto-send) has no per-message human-approval gate.

## Absent — Security hardening (see SECURITY_AUDIT.md for full detail)

41. No API rate limiting anywhere.
42. No encryption at rest for stored integration credentials/secrets.
43. Hardcoded fallback `SECRET_KEY`/`JWT_SECRET_KEY` if env vars are unset.
44. Standalone WhatsApp bot's admin UI has no authentication; its operational endpoints use a
    weak default shared secret over a query string; its inbound Meta webhook is unsigned.

---

## Priority Roll-up (per audit brief Step 40 structure)

### Critical (required before selling to real customers)
Multi-tenancy (#10), signup/org-creation (#11), billing/subscription (#12), fake campaign send
(#1), hardcoded secret-key fallback (#43), no rate limiting (#41), bot admin UI/webhook auth
gaps (#44).

### High (important for production SaaS)
Usage limits/plan enforcement (#13), onboarding wizard (#14), password recovery (#15), encrypted
secrets at rest (#42), real deal/opportunity entity (#19), production infra — Docker/CI/
monitoring (#18), AI write capability for the workspace to be meaningfully "operate the CRM"
(#33-37).

### Medium (important for scaling)
Server-side pagination everywhere (#32), table sorting (#31), visual workflow builder (#27),
time-based triggers (#28), bulk import (#30), SMS/voice channels (#20-21), ticketing system
(#23), campaign segmentation (#25).

### Low (nice-to-have)
Calendar sync (#22), knowledge base (#24), open/click tracking (#26), custom fields (#29),
dead-code cleanup (#6-9, #17 note re: otp_secret).
