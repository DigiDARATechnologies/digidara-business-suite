# Automation to CRM workspace connection - 13 October 2026

## User flow
1. CRM admin: Settings > Connected Products > Automation > Generate connect code.
2. Automation owner: dashboard > CRM connection > paste the code > Connect CRM.
3. CRM user with leads/create permission: Leads > Sync Chatbot, Sync WhatsApp,
   Sync Instagram, or Sync Messenger. Each button uses the same linked Automation
   workspace and sends only the selected channel. Neither connecting nor capturing
   sends leads automatically.
4. Disconnect from either product. Missing/revoked links fail closed; there is no legacy
   tenant fallback, email auto-link, or cross-workspace source selection from the browser.

The CRM code lasts 15 minutes, is single-use and stored hashed. CRM's existing mapping
and one-to-one constraints cover canonical source_system chatbot and the Automation UUID.
Automation derives its UUID from the authenticated DB user. The link is stored ONLY in
CRM; shared server credentials authenticate redeem/status/unlink. Codes cannot be redeemed
for another product. Non-owners cannot manage Automation connections.

A manual CRM channel click starts a persisted sync job and CRM polls its status. Delivery
attempts a snapshot of that channel's queue once in internal batches of 20, with no
elapsed-time or lead-count cutoff. Failed rows not yet due and leased rows remain
waiting; rejected/gave_up rows are not automatically retried. New events captured
after the delivery snapshot wait for the next sync. Duplicate clicks reuse the active
tenant/channel job; another channel can run independently.
A server restart marks interrupted jobs failed and releases the active-job slot;
a manual click resumes the remaining queue once event leases expire. The UI displays
the interruption reason. No sync is started merely by capturing or linking.
Migrations through 0036_crm_sync_channels must run before starting the new backend.
0036 adds the nullable job channel and widens the unique active-job key so it can
hold workspace UUID plus channel. Existing general-sync jobs remain intact. Roll
back application code while retaining the additive schema; 0036 requires manual
schema rollback to preserve channel job history.

Chatbot includes website/widget/chatbot lead channel values. The other three
buttons match whatsapp, instagram, and messenger exactly. Queue queries join
lead_id and tenant_id to the saved lead, so older payloads without channel metadata
still work without payload rewrites. New payloads include channel metadata while
retaining source_system=chatbot and the existing CRM integration identity.

A manual channel sync prepares eligible saved leads that do not yet have an outbox
row. It never requeues or rewrites existing accepted/rejected/gave_up events. This
recovers an earlier enqueue failure or an eligible historical social lead only
when the owner clicks Sync. Phone corrections in Automation also enqueue locally;
Meta webhook paths and the shared chat-details service queue eligible social leads.
Leads without a phone remain local, and the sync result reports missing_phone for
the selected channel. Add a valid phone in Automation before syncing them.

Only matching explicit accepted receipts mark delivery/sync timestamps complete.
Skips become rejected and require approved manual requeue; retryable failures cap at eight
attempts as gave_up. Per-event lease claims prevent concurrent active senders, and result
writes are fenced by token. CRM accepted receipts prevent repeated lead mutations.
Existing CRM lifecycle/assignee/category data is preserved; Automation notes append activity.
The CRM labels/filter and sync button use Automation, retaining chatbot internally for
existing data/protocol compatibility. Source answers must satisfy CRM's custom requirements;
missing mandatory custom fields are reported, never silently marked delivered.

## Verification
CRM: python -m unittest discover -s tests -p "test_*.py" from backend:
495 tests, OK, 916.354 seconds. Automation: python -m pytest -q from backend:
345 passed, 13 subtests passed (83.01 seconds). CRM frontend production build passed.
The Automation frontend was unchanged. Local tests ran under Python 3.11; new
Python 3.12 validation runs in CI only after an approved push.

Coverage includes all four channel/tenant filters, older payloads without channel,
independent jobs and same-channel duplicate clicks, unknown-channel rejection,
CRM permissions/link checks, corrected phones, missing-phone counts, recovering an
unqueued saved lead without requeueing rejected events, and Messenger/Instagram
phone collection queuing without delivery. Migration 0036 was exercised using
Alembic against disposable SQLite: existing job/state preserved, channel column,
64-character active key and unique constraint verified. MySQL upgrade is checked
as part of a separately approved deployment.

## Proposed channel rollout (approval required)
1. Review separate product-only diffs; push approval covers product/crm_latest and
   product/web-chatbot separately. Both CI workflows test/build without deploying.
2. Back up both databases and source/env directories; compare changed deployed files
   against the reviewed parent commits. Wait for active sync jobs to finish before
   restarting a backend. Preserve existing env, compose, proxy config and workspace links.
3. Verify the existing shared integration and sync credentials match internally without
   displaying their values. No new credentials or rotations are part of this change.
4. Deploy Automation backend first under /opt/automation-stage-93ea40d. Build backend,
   run Alembic through 0036_crm_sync_channels, recreate only backend. Verify health,
   job schema/constraint and all four channel values in the sync request API schema.
5. Deploy CRM backend/frontend under /opt/crm-test; rebuild/recreate those services,
   verify health/login and the four-button bundle. Update both deployment markers.
6. Preserve existing connections; do not create links or trigger any live lead sync as
   a deployment check. Manual sync can prepare previously unqueued eligible leads;
   accepted/rejected/gave_up outbox rows are not replayed or reset.
7. Roll back CRM application code first, then Automation if necessary; retain additive
   job/claim columns and their history. Schema downgrade requires a separately approved
   manual plan. Never force-push either product.

Queue semantics: one stable capture event per lead, containing its captured snapshot
and any summary available at enqueue time. Later edits do not rewrite existing events
or create another event after acceptance. Delivery jobs start only on a manual request.
