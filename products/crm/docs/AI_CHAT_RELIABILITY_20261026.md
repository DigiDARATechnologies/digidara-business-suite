# CRM assistant reliability - 26 October 2026

## Request and reproduced failures
The assistant must answer from the signed-in workspace and prepare supported CRM actions from natural instructions. User examples: "how many leads we have" and "can you run the whatsapp campaigns".

Read-only server diagnostics reproduced a valid model count plan with dataset/operation nested under query. The server expected flat fields and asked the user to identify a dataset instead of answering. The planner payload was 19,247 characters but was sliced at 16,000 characters, cutting its JSON and tenant configuration. "What is my workspace name?" was incorrectly treated as an employee lookup.

## Changes
- Normalize nested query/arguments before existing tool validation. All dataset, field, tenant, owner and permission checks remain server-owned.
- Send complete JSON to the existing providers. Provider/model configuration is unchanged.
- Read workspace name/code from the current tenant. Do not treat "my workspace" as an employee assignment.
- Answer simple workspace lead/customer/task counts directly with authorized database queries, without an external model dependency.
- Allow natural customer/campaign/employee target lookup before demanding a numeric ID; resolve exact emails through the scoped table, not only the latest 200 records.
- Allow a model to extract already-supplied creation fields before asking for them again. A new read question no longer fills an unrelated pending write field. Assignment follow-ups can resolve "me" or a configured employee name.
- Explicit campaign launch requests select the campaign from scoped records. A generic request asks which campaign and lists up to eight available draft/validated/paused campaigns. No model chooses an arbitrary campaign. Name/ID follow-ups prepare an action confirmation.
- Campaign launch requires confirmation, send permission, current template/audience validation, and cannot relaunch an already queued/sending/completed/sent campaign.

## Verification
AI-focused tests passed, covering existing CRUD confirmation/permissions/tenant isolation and new nested query, nested customer edit, workspace identity, complete JSON, new-question handling, model-independent counts and campaign selection tests. Additional targeted tests verified cross-tenant campaign exclusion, missing send permission and duplicate launch rejection. Server diagnostics used existing workspace data read-only; counts were checked against direct database counts. Synthetic mutations run only in isolated test databases. No live campaign or WhatsApp delivery was launched.

The full CI suite and deployment must pass before rollout is complete. No schema migration or credential changes are required. The assistant remains limited to its registered CRM actions; arbitrary SQL or unrestricted changes are not enabled. External provider failures can still affect complex requests, and Meta/payment/account eligibility remains separate from campaign queueing.

## Rollout result
Pushed 7373678 to product/crm_latest after rebasing onto teammate commit 5ea6c43. CI run 40317367620 passed all 613 backend tests (469.651 seconds), frontend build and container checks. The first deployment rolled back due to stale frontend nginx resolution of the replaced backend container. Backed up /usr/local/bin/deploy-crm.sh to /opt/crm-test-backups/deploy-script-before-proxy-reload-20261026.sh, added CRM-only nginx configuration validation/reload after Compose and reload during rollback, and passed bash syntax validation. Reran only the failed deployment job successfully. Server VERSION matches 7373678 and public /api/health returns 200. The CRM chat browser check passed workspace answers and campaign confirmation/results on desktop/mobile with mocked APIs. Read-only deployed-code checks matched the workspace database lead count and required campaign selection. No live campaign or message was launched.

## Follow-up: duplicate form labels
A real conversation revealed two tenant-defined Course Name fields: an active select and a historical text field in another form. Building a label-to-key dictionary from all forms selected the historical key for a required active field. The next reply therefore failed current-form validation. Clarification key resolution and dropdown canonicalization now use the same selected form as validate_manual_lead. Pending values with a known historical key may migrate only to one active same-tenant field with the exact same label. Conflicting alias values ask for clarification; unknown keys still fail normal validation. Existing broken conversations can recover without discarding supplied name/phone. Two regressions reproduce the three-message flow and historical-key recovery. All 85 AI-focused tests passed. Read-only validation against the affected workspace accepted the course option and proceeded to its other configured required fields; no lead or action was created. Full CI/deployment pending.
