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

## Channel selection dialogs
Each of the four CRM buttons opens a dialog matching the Voice AI layout, with
Hot/Warm/Cold/Unrated counts and a separate No conversation yet option. The four
scored groups default selected; No conversation yet defaults unselected. The
primary button shows the selected eligible count before starting a background job.

The preview is read-only. It counts eligible existing pending/due-failed events
plus eligible saved leads that do not yet have an outbox event, without creating
jobs or queuing anything. Terminal events, future retry timestamps and live event
claims are excluded. Phone-less, unqueued contacts are reported separately.

No conversation yet means no visitor Message exists for the saved conversation
and tenant. It takes precedence over score, so the groups are disjoint. After the
first visitor message the lead belongs to Hot/Warm/Cold/Unrated according to its
current lead_score; agent welcome messages alone do not count as a conversation.

Only selected groups are prepared/selected for delivery. Unchecked existing events
remain untouched and unchecked unqueued leads remain local. Groups are evaluated
when the worker snapshots its queue; later classification changes do not expand
that snapshot. Existing payloads remain frozen. Contact-only imports do not promise
automatic replacement of that snapshot with later conversation details.

Migration 0037_crm_sync_tiers adds nullable tiers_json to CRM jobs. The normalized
selection is persisted, forwarded to the worker and returned with job status.
Same-channel duplicate clicks reuse a job only when their selections match;
different active selections return 409. Legacy requests with no tiers retain their
prior unfiltered behavior. Empty/unknown selections are rejected in both products.

## Verification for the selection dialog change
CRM full unittest suite: 506 tests OK (434.032 seconds). Automation full pytest
suite: 353 passed, 18 subtests passed (35.54 seconds). CRM frontend build passed.
Local runtime is Python 3.11; Python 3.12 validation is performed in CI only after
an approved push. Disposable Alembic upgrade to 0037 preserved an existing job,
its channel and status, leaving legacy selection NULL.

The first Automation full runs exposed coarse-clock ties in existing chat tests
on Windows: 1000 rapid utcnow calls produced one distinct timestamp. Fixture-only
ordered timestamps were added to EngineBase and WhatsApp opt-out tests; explicit
test timestamps are preserved. The uninstrumented full suite then passed. Production
message handling/timestamps were unchanged.

## Proposed rollout (approval required)
1. Fetch current product branch tips and preserve teammate commits. Review separate
   product diffs; push product/crm_latest and product/web-chatbot only after approval.
2. Back up both databases and source/env directories. Compare live changed files,
   preserve env/compose/proxy and links, and wait for active sync jobs before restart.
3. Deploy Automation backend first, applying Alembic through 0037. Verify health,
   stored selection column and authenticated summary route/schema without syncing leads.
4. Deploy CRM backend/frontend, verify health/login and selection-dialog bundle,
   then update deployment markers. Preserve existing workspace links and credentials.
5. Do not initiate a live sync/replay as deployment validation. On code rollback,
   restore CRM first, then Automation, retaining additive job/claim schema and history.
   Never force-push either branch.


## Channel source labels and filters (prepared change)
CRM retains the Automation channel in nullable leads.source_channel and sets source
to chatbot, whatsapp, instagram or messenger for new channel-tagged imports.
source_system stays chatbot: workspace linking, signatures, event receipts and
external IDs retain their existing integration identity. website/widget/chatbot
sender values all display as Chatbot. Only authenticated Automation integration
payloads can supply this provenance; other integration channel fields are ignored.

Source labels use known channel metadata throughout the table, mobile cards,
pipeline and drawer. The filter contains the four channel labels once, plus the
existing native/custom options and Automation (all channels) aggregate. Channel
filters include matching native sources and matching channel-tagged imports, not
other channels or unclassified legacy Automation rows. Tenant and role scopes
remain enforced. An imported source absent from manual-source settings remains
visible and can be retained when editing that existing lead.

Older captured payloads and accepted receipts are not rewritten/replayed. Unknown
legacy imports keep the Automation label. Read-only matching on the test server
confirmed one existing Messenger import using exact CRM tenant/external ID and
the linked Automation workspace/lead/outbox. A guarded label-only SQL backfill is
prepared in the review artifact folder; it has not been executed.

Before deploying, back up CRM database/source/env, apply
backend/migrations/20261013_automation_source_channel.sql, copy reviewed files and
rebuild backend/frontend. The bootstrap schema includes the same nullable column
and idempotent upgrade call. Retain additive schema on code rollback. Preserve
server env/compose/proxy and current workspace links. Push/deploy and the one-row
backfill require approval; no live lead sync is needed or proposed.

Validation: 511 CRM unittest tests passed; 28 focused receiver/filter tests passed.
Frontend build and schema-contract checks passed. Manual SQL has not run on the
live database. The historical backfill additionally requires the old generic
source value chatbot, preventing replacement of a concurrent manual source edit.
