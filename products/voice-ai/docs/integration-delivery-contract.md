# Acceptance, bounded retry and delivery eligibility

Deploy CRM first. Normal signed CRM outbox delivery always requires an explicit receipt:
```json
{"results":[{"event_id":"voice.call.completed:123","status":"accepted","lead_id":17,"created":false,"updated":true}]}
```
CRM returns accepted, skipped(reason), or failed(reason). Only accepted receipts persist,
unique by CRM tenant/source/event ID. A replay of accepted returns its original result
without another update. Skipped/failed reservations are removed before commit, so the
same event ID is processed fresh after data/configuration or transient issues heal.

Voice CRM sender: accepted plus HTTP 2xx marks delivered. Skipped becomes rejected,
retains its reason and has no retry time. Failed stays retryable with bounded backoff;
at eight failed attempts it becomes gave_up with no retry time. Preexisting failures
already at the cap are retired without another HTTP attempt. rejected/gave_up are
excluded from automatic selection/waiting counts; only approved manual requeue can
reactivate them. Sync/API/UI reports accepted, rejected, failed and gave_up separately.

General outgoing webhook transport: per-event acceptance is required ONLY for URL paths
starting /api/integrations/inbound/ (DigiDARA CRM receiver). Other destinations preserve
ordinary 2xx-as-delivered compatibility; response bodies are never persisted/displayed.
Both transports refuse redirects. Structured CRM reasons have embedded URLs redacted;
network exceptions retain types only; legacy free-form error display is masked.

Background retry requires auto_send enabled; automatic call-event delivery also honors
the switch. Manual Send now works when auto_send is off, and its panel displays real
eligible waiting counts. Shared _deliver never gates on auto_send. Eligible
outbox events must have created_at strictly later than api_credentials.created_at for
that tenant's webhook provider. Saving a new webhook does not backfill history. The
cutoff is original credential creation (not rotated_at/updated_at); toggling auto-send
or changing URL does not reset it. Removing/recreating credentials yields a new cutoff.
The SQL creation-time filter is shared by delivery/retry/waiting counts. Disabled tenants
do not consume the retry loop's max-enabled-tenant budget.

Claims: atomic token/five-minute lease, committed before HTTP; outcome writes fenced by
token. Abandoned eligible queued events recover after expiry. A crash may cause network
re-delivery, so CRM accepted receipts remain necessary; transport is not exactly-once.
Replayed acceptance counts accepted but not newly created/updated.

No live queue reset, push, deployment, restart, nginx reload, rotation, deletion or replay
was performed. See CRM deployment/reconciliation plans for required approvals.
