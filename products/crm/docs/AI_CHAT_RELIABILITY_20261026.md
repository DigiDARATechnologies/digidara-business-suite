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
