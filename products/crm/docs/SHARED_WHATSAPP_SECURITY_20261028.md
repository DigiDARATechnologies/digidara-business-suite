# Shared Automation WhatsApp inbox - implementation and security review

## Implemented behavior
CRM WhatsApp Messages reads the linked Automation workspace inbox using a read-only signed API. Existing history is available immediately; refresh retrieves new messages. Pagination supports more contacts and older messages. There is no new Meta callback, historical import job, replicated message table or automatic responder in CRM. Automation remains the reply/handoff owner. CRM-origin campaign messages remain in CRM campaign/communication logs and are not mirrored into Automation by this feature.

Eligibility requires both an existing connect-code workspace mapping and the same configured Phone Number ID. Sharing an email or Meta app does not grant access. No same-number onboarding subscription override was added. Reconnecting a shared WABA through the separate embedded signup flow must still be coordinated rather than taking over Automation.

The live test workspace already has the required mapping and matching number; no credentials or Meta subscriptions need changing. Existing service credentials match. Unlinked tenants retain the existing guarded legacy inbox behavior. Number mismatches fail closed instead of silently falling back to unrelated history.

## Security checks
- User-facing CRM endpoints retain communication/view permission and authenticated tenant scope.
- Staff without workspace-wide assignment permission see only contacts visible through scoped CRM leads/customers. Unassigned contact history is rejected before remote access.
- Source workspace and number are resolved by CRM; browser-supplied tenant IDs cannot override them.
- Automation queries constrain tenant, owned WhatsApp connection, agent, channel and each message tenant. Identical visitor phone numbers in other workspaces do not grant access.
- Service API key plus HMAC-SHA256 over a dedicated protocol namespace, timestamp and exact request bytes. Missing/wrong credentials, altered bodies and signatures from another protocol fail.
- Timestamp validity is limited to 60 seconds. Repeated authorised reads within that window are deliberately idempotent and cannot create a message, charge, AI response or handoff.
- API request size and pagination are bounded. No message sending endpoint was introduced.
- Fixed HTTPS destination; redirects disabled. No user-configurable URL is followed and provider credentials/tokens never reach the browser.
- React renders messages as text; no HTML rendering is used. Stale contact-detail requests are cancelled logically on selection changes.
- Status relay accepts only the exact old/new CRM endpoints, preserving Meta's original signature and body.

## Verification
Automation full suite: 406 tests plus 22 subtests passed. Further corruption/channel/pagination tests passed in a 16-test targeted run. CRM shared-inbox permission/signature/error tests: 6 passed. CRM frontend production build passed. Initial Automation unittest invocation skipped pytest fixtures and failed; correct pytest invocation passed.

Initial full CRM run: 623 tests with four unrelated employee-invitation failures caused by fixtures without additional seats after upstream per-license pricing change. Fixture seats were added to the three affected test modules; no production billing rule was changed. Final full-suite and deployment results will be appended.

Read-only server validation: matching workspace yields one conversation and six messages; foreign workspace number returns409; message count unchanged. No real WhatsApp message was sent. Public endpoint and authenticated end-to-end deployment smoke checks follow after both releases.

Follow-up validation: full625-test run found3 remaining old fixture failures because extra seats do not apply to trial limits. These fixture tenants now explicitly have active licensed subscriptions and five extra seats; 32 focused tests across invitation, employee deletion, roles and shared inbox passed. Production billing code unchanged. Final full CI is required before deployment. Private inbox responses now use no-store.
