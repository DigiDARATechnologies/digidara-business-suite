# Voice AI shared-service usage and tenant data lifecycle

## Shared DigiDARA providers

OpenAI, Groq, ElevenLabs, Sarvam, and the DigiDARA Google Sheets service account
remain shared DigiDARA integrations. Shared access does not make usage global:
every application-initiated request must be attributed to the authenticated or
call-correlated `tenant_id`. `shared_service_usage` records provider, operation,
aggregate quantity/unit, estimated cost when available, outcome, and an opaque
resource reference. It must never contain credentials, prompts, spreadsheet
row values, transcripts, or customer contact data. OpenAI Realtime token counts
and estimated costs remain in `realtime_usage`, now explicitly tenant-keyed;
its tenant must match the owning `call_logs` row.

The shared usage ledger is the basis for per-tenant quotas, cost reporting, and
audit review. Unknown provider prices remain NULL rather than being fabricated.
Google Sheets metering counts service requests, not rows. Text-generation
providers are metered by request; Realtime is metered by actual reported
tokens. Supplementary external TTS is metered per call until provider-specific
usage/cost detail is available. The ledger also records campaign Q&A,
dashboard/campaign chat, post-call analysis, connection prewarm, and greeting
prewarm requests when those calls use a configured shared provider.

## Retention and deletion

- A new tenant defaults to 90 days (`tenants.data_retention_days`). Tenant
  administrators can set 1–3650 days. The configured value is snapshotted on
  each new call as `call_logs.recording_retention_until`; policy edits affect
  future calls and do not silently extend or shorten existing records.
- Once expired, recording playback is denied. An administrator can preview
  affected counts and explicitly run retention with the confirmation phrase
  `DELETE_EXPIRED_CALL_CONTENT`.
- A retention run requests permanent deletion of each expired Plivo recording,
  deletes Realtime token detail, per-call conversation messages, and lead
  qualification detail, and scrubs transcript/summary content from call logs.
  Call status, duration, tenant/campaign/customer references, and cost totals
  are preserved for operational/accounting history. If provider deletion
  fails, local content is still scrubbed and only the opaque recording ID stays
  for retry; playback remains blocked.
- Customer records, campaigns, knowledge content, suppression entries, and
  audit records are not removed by call-content retention. They remain tenant
  exportable and are retained until the corresponding tenant/customer lifecycle
  deletion is explicitly implemented and audited. Google Sheet source rows are
  customer-owned external data and are not altered by retention/export.
- Tenant export is an authenticated tenant-admin ZIP. It includes tenant-owned
  business, call, usage, knowledge, conversation, and audit datasets while
  excluding password hashes, encrypted provider credentials, OAuth tokens, and
  raw payment/provider webhook payloads.

Retention is an explicit tenant-admin action, not an automatic startup task, so
deployment cannot unexpectedly delete existing customer content. A scheduled
purge can be added after owners approve the timing and have reviewed the first
preview counts.

## Tenant isolation verification

`tests/test_shared_tenant_data.py` simulates two tenants and verifies that usage
records, Sheet audit references, export queries, and retention previews keep
each tenant's identifier in the data-access boundary.
