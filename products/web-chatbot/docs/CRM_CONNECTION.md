# Automation to CRM workspace connection - 13 October 2026

## User flow
1. CRM admin: Settings > Connected Products > Automation > Generate connect code.
2. Automation owner: dashboard > CRM connection > paste the code > Connect CRM.
3. CRM user with leads/create permission: Leads > Sync Automation. Automation captures
   locally; neither connecting nor capturing sends leads automatically.
4. Disconnect from either product. Missing/revoked links fail closed; there is no legacy
   tenant fallback, email auto-link, or cross-workspace source selection from the browser.

The CRM code lasts 15 minutes, is single-use and stored hashed. CRM's existing mapping
and one-to-one constraints cover canonical source_system chatbot and the Automation UUID.
Automation derives its UUID from the authenticated DB user. The link is stored ONLY in
CRM; shared server credentials authenticate redeem/status/unlink. Codes cannot be redeemed
for another product. Non-owners cannot manage Automation connections.

A manual CRM click starts a persisted sync job and CRM polls its status. Delivery
attempts the complete click-time queue once in internal batches of 20, with no
elapsed-time or lead-count cutoff. Failed rows not yet due and leased rows remain
waiting; rejected/gave_up rows are not automatically retried. New events captured
after the click wait for the next sync. Duplicate clicks reuse the active tenant job.
A server restart marks interrupted jobs failed and releases the active-job slot;
a manual click resumes the remaining queue once event leases expire. The UI displays
the interruption reason. No sync is started merely by capturing or linking.
Migration 0035_crm_sync_jobs must run before starting the new backend.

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
489 tests, OK, 877.648 seconds. Focused integration tests: 46 passed.
Automation: python -m pytest -q from backend: 333 passed, 5 subtests passed (70.70 seconds).
Both frontend production builds passed (CRM 3.82 seconds; Automation Next typecheck/build).
Local runtime: Python 3.11.0, Node 24.21.0. Automation CI specifies Python 3.12, so exact
Python 3.12 execution remains a CI check after an approved push; no claim of that runtime.
Alembic upgrade was also exercised on disposable SQLite: both claim columns added and an
existing pending row preserved. MySQL migration/concurrency stress and live UI/login tests
were not run. React review checked hook ordering, abortable initial fetch, owner gating,
labels/alerts/button types, reused components and no client-side integration secrets.

## Approved rollout required (not performed)
Read-only live check: Automation has 11 pending events and two tenant UUIDs. Its four
shared CRM integration/sync environment keys are absent. No real tenant link was created,
no event imported/requeued, and no credentials printed or changed.

1. Fetch both remote product tips; preserve teammate commits and review product-only diffs.
   Push approval is required separately for product/crm_latest and product/web-chatbot.
   CRM and Automation CI do not deploy.
2. Back up CRM DB/code and Automation DB/code, compare changed files to current runtime.
   Use existing deployment compose files, ports and env files; do not replace server configs.
3. Securely configure Automation server environment (never put values in source/chat/logs):
   CRM_INTEGRATION_URL=https://crm.digidaraaibusiness.com/api/integrations/leads;
   CRM_INTEGRATION_API_KEY and CRM_INTEGRATION_SIGNING_SECRET match existing CRM operator
   secrets; optional CRM_CONNECT_BASE_URL includes /api/integrations.
   CRM_SYNC_TRIGGER_API_KEY must match CRM's CHATBOT_SYNC_API_KEY; reuse a configured value
   or create one only with approval. Set CRM CHATBOT_SYNC_URL to the public Automation
   /api/leads/sync-crm endpoint after verifying actual nginx routing. No token rotation is
   implied. Container recreation is needed for changed environment values to take effect.
4. Deploy CRM first into /opt/crm-test, with reviewed files/backups and selective rebuild.
   Existing link/receipt tables and one-to-one index are reused; no new CRM SQL migration.
   Check health/login page and update .deployed_commit only after success.
5. Deploy Automation manually into /opt/automation-stage-93ea40d. Back up host MySQL database
   automation first; apply Alembic 0034_crm_delivery_claims before using the new delivery
   code, preserving existing pending rows. Rebuild selected backend/frontend under approved
   restart scope. Verify health and claim columns and record the deployed SHA.
6. Workspace admins generate/redeem a fresh code AFTER rollout. Do not guess which of the
   two Automation workspaces should be linked; the logged-in owner selects their workspace.
   Linking does not flush the 11 pending events. Review captured payloads/custom-field
   requirements before an explicitly approved initial sync; new leads can trigger existing
   CRM acknowledgement behavior. Never auto-requeue rejected/gave_up or replay accepted.
7. Rollback uses backed-up code/env; keep additive claim columns unless a separate approved
   schema rollback is needed. Neither product should be force-pushed.

Queue semantics retained: one stable capture event per lead. It contains the captured
snapshot (including a conversation summary if present at enqueue time). Later source edits
or newly generated summaries do not create a second event after acceptance. This change
adds safe workspace linking/manual import, not two-way editing or automatic background sync.
