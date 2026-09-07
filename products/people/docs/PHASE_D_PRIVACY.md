# Phase D — Privacy and outbound containment

Scope: N15, immediate N13 WhatsApp containment, privacy-relevant N19 logging,
and K7 unreachable chatbot lead/OTP cleanup. No schema migration.

## Provider boundary

Authorized deterministic HR handlers still run locally before conversational
fallback. Their responses carry server-issued context_policy=internal_only.
This metadata is descriptive, not an authorization credential accepted from a
browser. Both chatbot endpoints ignore ALL submitted history, including messages
labelled user, assistant, system, public, or provider-safe. Service-level intent
classification and knowledge responses also exclude history for direct callers.

The only conversational user content sent to the provider is the current bounded
message. Static product knowledge and server-selected role/intent instructions
may also be sent. Database rows and deterministic results are never added.
Legacy generated-SQL and row-humanization entry points fail closed; changing
AI_SQL_ENABLED cannot reactivate those paths. The configuration default and
Compose value remain false.

This is automatic-context containment, not a DLP filter for private information
that a person deliberately types or pastes into a new message. Follow-ups must
include enough context in the current question; unverified history is not used.

## Browser lifetime and upgrade

ChatbotWidget stores messages only in React state, for both internal and public
chat. It sends only the current message, and never restores or persists chat
text. The old digidara_chatbot_* storage namespace (including unclassified v2
histories) is purged on client initialization, chat mounting, and identity reset.
If storage access fails, no history is restored or sent.

The widget remounts for identity/session-generation changes, aborts old requests,
and checks the captured privacy epoch and session generation before displaying
responses. Logout invalidates private chat immediately, before network completion.
Ordinary refresh rotation does not bump the session generation. Storage events
handle cross-tab identity changes. Old running tabs need to reload to execute the
new frontend, but the upgraded backend rejects their history immediately.

## WhatsApp policy

All current WhatsApp sends are disabled. Global credentials, phone numbers,
templates, request tenant_id, and the HikCentral owner slug do not establish a
WhatsApp destination-to-tenant binding. There is no supported provably owned
legacy WhatsApp path in this schema/configuration, so none is guessed or enabled.

send_template and send_leave_application_alert return a fixed disabled outcome
without network I/O. Daily report sending returns before querying private report
data. Authorized report preview is retained and reports recipient_configured=false.
Leave submission remains successful with whatsapp_sent=false. Manual report send
returns failure with no private report body or destination. No new integration
configuration tables, scheduler changes, retry queues, or ownership flags exist.

## Logging and K7

Chatbot prompts/history, raw provider exceptions, webhook bodies, and private
daily report output are no longer logged by the affected paths. Diagnostics use
fixed event names and bounded attempt metadata. WhatsApp has no network/payload
logger in the contained implementation.

The unreachable public lead/OTP state machine and its OTP/payload logger were
removed after checking People callers and tests. Password-reset/activation email
code and historical database tables are unchanged. General webhook signature and
delivery processing remain deferred.

## Validation

Backend: backend/tests/security/test_phase_d.py mocks provider requests and uses
the existing disposable MySQL fixture for authorized HTTP/SQL scenarios. Never
point PHASE_A_MYSQL_TEST_PORT at an existing or production database.

Client:

    node --experimental-strip-types --test client/tests/session-client.test.mjs client/tests/phase-c-session.test.mjs client/tests/phase-d-chat-privacy.test.mjs

The new client tests cover cleanup, logout, account switch, cross-tab generation,
late/aborted responses, and widget persistence/request wiring. People CI includes
them explicitly; full pytest discovers backend Phase D tests automatically.

## Deferred

Schema authority, credential consolidation, financial integrity, fractional leave,
geofencing, attendance/resignation races, report semantics, scheduler reliability,
tenant integration architecture, distributed limiting, Docker packaging/readiness,
SMTP recovery, and transaction/audit recovery are not fixed in this phase.

## Security regression matrix

Backend tests below are in backend/tests/security/test_phase_d.py; client tests
are in client/tests/phase-d-chat-privacy.test.mjs. All provider responses are mocked.

| Scenario | Expected | Actual | Test |
| --- | --- | --- | --- |
| Private HR deterministic answer | Authorized local answer, no provider call | Pass for payroll, leave, attendance, employee list; unauthorized payroll stays local | test_private_answer_then_fallback_excludes_history; test_deterministic_payroll_denial_never_uses_provider |
| Private answer followed by provider fallback | Prior private marker excluded | Pass across all four domains | test_private_answer_then_fallback_excludes_history |
| Forged assistant history | Excluded | Pass for assistant, user, and system history | test_forged_history_is_excluded_on_public_route |
| Forged safe/private metadata | Cannot establish provenance | Pass for all tested metadata variants | test_forged_history_is_excluded_on_public_route |
| Old persisted browser history | Purged; never restored or transmitted | Pass | upgrade purges unclassified history; browser smoke |
| Logout | Immediately invalidate private state and late responses | Pass, including slow logout transport | logout invalidates private request; browser smoke |
| Account switch | Account B cannot inherit Account A output | Pass, including delayed response | account switch rejects delayed Account A output; browser smoke |
| Normal provider-safe conversation | Mocked classifier and answer work | Pass | test_forged_history_is_excluded_on_public_route; test_service_entry_points_ignore_history |
| Missing WhatsApp ownership | No send/network I/O | Pass for both tenants | test_whatsapp_has_no_provable_owner_even_with_global_configuration |
| Wrong-tenant WhatsApp destination | No send/network I/O or destination disclosure | Pass; even configured global destinations are rejected for both tenants | test_whatsapp_has_no_provable_owner_even_with_global_configuration; test_report_http_send_fails_closed_for_both_tenants |
| Explicitly valid owner destination | Permit only if independently provable | Not supported by current architecture; remains disabled, with no inferred owner | test_whatsapp_has_no_provable_owner_even_with_global_configuration |
| Sensitive log marker | No private marker in affected logs | Pass for provider errors, HR fallback, webhook, and WhatsApp rejection | test_provider_failure_logs_neither_payload_nor_exception; test_webhook_body_not_logged; private-answer and WhatsApp tests |
| Legacy lead/OTP path | Removed behavior cannot expose OTP | Pass; old fields ignored and never forwarded | test_k7_no_otp_helper_or_lead_state_machine |

## Change inventory

Ten existing files changed:

- .github/workflows/people-ci.yml: add Phase D client tests to the existing command.
- backend/app.py: remove daily outbound report content from its log.
- backend/routes/chatbot.py: enforce current-message-only inference; remove dead lead/OTP code.
- backend/routes/leave.py: fixed notification exception response/log.
- backend/routes/whatsapp.py: remove webhook payload log and mark recipient unavailable.
- backend/services/ai_hr_service.py: discard history, remove SQL/row provider paths, minimize diagnostics.
- backend/services/attendance_report_service.py: reject outbound delivery before report construction.
- backend/services/whatsapp_service.py: disable unowned outbound delivery.
- client/src/components/ChatbotWidget.tsx: memory-only messages and session-bound request lifetime.
- client/src/lib/session-client.ts: upgrade purge and identity/logout invalidation hooks.

Four new files:

- backend/tests/security/test_phase_d.py
- client/src/lib/chat-privacy.ts
- client/tests/phase-d-chat-privacy.test.mjs
- docs/PHASE_D_PRIVACY.md

All paths except the People-only workflow are relative to products/people/.

## Audit starting state and data flow

Before editing, branch product/people was at
c344802e9d67a78f6e8645d4eb0c4dee803cf0b5 with a clean working tree.
Commits 27f75cc (A), 72012f8 (B), and 7b56106 (C) were verified ancestors.

N15 was confirmed in the code: an authorized deterministic HR response was
stored in browser history, sent on a later question, accepted by the backend,
and inserted into intent/knowledge provider messages. AI_SQL_ENABLED=false
only blocked generated SQL; it did not prevent this history path.

Before: current question -> local HR answer -> browser localStorage/history ->
later request history -> classifier/knowledge messages -> external provider.

After: current question -> authorized local HR handler -> internal-only answer
held in active React state. A later request supplies only its current question;
the backend discards all submitted history. If local handlers do not answer,
the provider receives that current question plus static server-selected context.
Legacy database-row humanization cannot create another provider path.

N13 before: tenant-qualified leave/report data -> global WhatsApp settings and
recipient -> external request. N13 after: all notification entry points return
a fixed disabled result; no destination is inferred and no HTTP request occurs.

The supported deterministic routing/authorization implementation is unchanged.
No migrations were added or edited. No tenant integration ownership table or
configuration flag was introduced. The global WhatsApp settings are insufficient
to prove ownership, so the optional valid-owner legacy path is not supported.

## Validation results — 2026-09-07

| Check | Result |
| --- | --- |
| Targeted Phase D first run | 31 passed in 86.36s |
| Phase A | 70 passed in 486.72s |
| Phase B | 27 passed in 128.07s |
| Phase C | 42 passed in 229.40s |
| Phase D regression rerun | 31 passed in 68.34s |
| Tenancy | 23 passed in 5.85s |
| Full backend pytest | 221 passed in 577.43s |
| Client existing / Phase C / Phase D | 9 + 8 + 8 = 25 passed |
| Python compile / Flask import | 72 Python files compiled; import passed; AI_SQL_ENABLED=false |
| npm ci | Passed offline with lifecycle scripts enabled; 297 packages installed |
| npm run build | Passed; 3,308 modules transformed |
| Headless Chrome widget smoke | Passed: legacy cleanup, no persistence/history payload, account-switch late-response isolation, logout clearing |
| docker compose config --quiet | Passed with synthetic temporary configuration |
| Backend Docker image build | BLOCKED: offline pip could not obtain Flask dependency |
| Frontend Docker image build | BLOCKED: offline npm ci failed with npm exit-handler error; normal host npm ci/build passed |
| git diff --check | Passed |

All reported test runs had zero failures and zero skips. Full backend count
includes Phase A/B/C/D and tenancy; those rows are not additive unique coverage.
The headless widget smoke is an additional browser check, not part of the 25
Node tests. It used intercepted synthetic responses and no real API traffic.

Docker build attempts used network-disabled build steps; registry metadata was
resolved, but no real Groq, WhatsApp, HikCentral, SMTP, or production database
was contacted. Dependencies were not changed to bypass the offline failures.
Existing frontend bundle-size and Browserslist warnings remain out of scope.

The disposable MySQL fixture performs bootstrap and migration application plus
rerun checks; migrations themselves remain unchanged. Tests used a dedicated
container/database and blocked external provider I/O. Temporary frontend build,
smoke harness, synthetic environment, containers, database volume, and isolated
network were removed after validation.

Final diff: 10 tracked files modified (135 insertions, 681 deletions), plus the
four new files listed above. No staged changes, no sibling product changes,
and no commit, push, merge, or deployment. Branch and HEAD remain at the verified
starting state. Phase E/F/G/H and the listed deferred findings remain untouched.
