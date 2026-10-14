# Sync recovery and historical enquiry fixes — review and deployment plan

Prepared 2026-10-14. No push, deployment, settings update or replay performed for this change.

## Changes
- CRM progress polling retries temporary network/5xx/429 errors up to five times, preserves the last result, and offers Check progress again for the same job. It never repeats the start POST during progress recovery. Completed results show accepted/rejected/failed counts; running progress now shows those counts too.
- Automation promotes nonempty enquiry fields only from exactly one matching old CRM opportunity. Lifecycle and old assignee IDs are never sent as native updates. All history stays in notes.
- Historical migration payloads choose historical_import. CRM refuses a new historical record until that form is explicitly provisioned, rather than silently falling back to the default course form. Matched leads keep their existing form.
- CRM maps explicit native enquiry values to corresponding custom fields. Selects require an exact active option match, with no fuzzy or invented course selection.
- Approved separate historical form has optional text course/internship fields and keeps the workspace default form unchanged. Provisioning script defaults to preview and checks tenant 7 and digidaratechnologies@gmail.com.

## Important finding
The current old course strings do not exactly match any active option in the current Course Name select. Merely mapping the native field cannot resolve the missing custom field requirement. The user chose a separate optional-course historical-import form. This is configured separately; default form requirements remain unchanged.

## Deploy order (needs approval)
1. Fetch current product/crm_latest and product/web-chatbot; preserve teammate changes; rerun impacted checks if heads changed.
2. Back up CRM database/code/env/compose and Automation database/code/env/compose. Compare each server file before replacement. No secrets in output.
3. Deploy CRM backend and frontend via manual copy/rebuild in /opt/crm-test, preserving compose/env/proxy. Check health/login200.
4. Run CRM backend scripts/prepare_historical_import_form.py without --apply. Review destination/form change. After deployment approval, run it with --apply and verify the existing default form/requirements remain unchanged. Record before/after configuration checksums in restricted backup.
5. Deploy Automation backend in /opt/automation-stage-93ea40d from product/web-chatbot; verify health, schema head and runtime hashes. No Meta connection or live channel switch.
6. Validate all migrated payloads read-only against the provisioned form and confirm existing records retain their form/lifecycle/assignee.

## Targeted replay plan (separate explicit approval; NOT run)
Latest read-only migrated-event inventory: website delivered36, rejected44, failed6. There are other nonmigration events in the workspace; exclude them.
- Snapshot exact event/lead IDs, tenant, immutable source hash, current status, old payload hash, attempt count, claim/job status and expected new payload hash.
- Restrict to tenant e343b3be-0852-4cd9-8ff3-7c3ef76a5ddd, migration old-crm-20261014, channel website, status rejected with Course Name is required, or the reviewed failed network events. Exclude all delivered/accepted events, other channels/tenants, future retries and live claims. Refresh inventory at execution time.
- Rebuild the frozen payloads from current leads with historical_import form and complete history notes; restarting a job alone does not change already-frozen payload_json. Preserve event_id/event_key/external_id for accepted-only receipt idempotency.
- After approval, atomically update only the manifest-listed undelivered events with payload hashes/status guards, clear claims only if expired, reset retry state as explicitly reviewed, and requeue them. Never delete receipts or reset accepted rows.
- Run the reviewed channel job and reconcile each event to its accepted/skipped/failed result and tenant-7 lead/activity. Track partial acceptance honestly. Do not auto-send WhatsApp records as part of a Chatbot replay.
- Course information for ambiguous old opportunities remains in notes. Do not pick one historical Won/New status, merge identities by phone alone, overwrite existing assignees or replay old follow-ups.

## Limits
Historical conversation timestamps and old CRM notes/ownership provenance remain as previously documented. This patch does not perform native old-customer/activity restoration. Network/SSRF errors remain retryable; HTTPS/private-address checks are not weakened to make delivery pass.
