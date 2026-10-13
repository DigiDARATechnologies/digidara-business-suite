# Integration safety deployment (approval required)

No live configuration has been edited. Insert deploy/nginx-inbound-redaction.conf into
/www/server/panel/vhost/nginx/crm.digidaraaibusiness.com.conf before location /.
Place deploy/nginx-inbound-log-format.conf HTTP directives before server { and replace
the server access_log with the two directives shown there. This format omits request paths entirely. Location error logging
is suppressed because nginx error messages can contain tokens. The HTTP-scope maps protect server-level access logs even before location selection.
Require HTTPS; inspect upstream/container logs too. TLS/request parsing errors before
location selection may still include URIs in the server error log; restrict that log.

After approval: back up the existing config with root-only permissions, apply the
reviewed location, run /www/server/nginx/sbin/nginx -t, inspect the complete diff,
and ONLY after separate reload approval run /www/server/nginx/sbin/nginx -s reload.
A harmless synthetic INVALID-token request may be authorized to verify the log has
no URI; never use the real token for log testing. Rollback restores the backup and
requires another approved reload. No reload/test request was run during preparation.

Rotation plan (NOT executed): identify every sender of CRM tenant 7's incoming URL
(hint UEqk), protect retained historical logs, deploy redaction first, then have its
CRM admin regenerate via Settings / POST /api/integrations/inbound-webhook. Capture
the one-time URL in a secret manager, not terminal/chat/logs. Update all forms,
Zapier/Make/n8n flows, queued jobs and any Voice outgoing webhook settings. Tenant 42
currently has no outgoing webhook setting, so do not create one implicitly.
Coordinate cutover: regeneration invalidates the old URL immediately. Validate a
controlled event only with approval. Retained logs/backups containing the old token
must be access-restricted; deletion is a separate approval. The normal CRM link,
shared integration key/signing secret and sync URL do not need rotation for this URL.

CRM deployment: compare every changed local/server file, make root-only code/config
and DB backups, copy only reviewed files to /opt/crm-test, apply manual SQL migrations
(after preflight checks), rebuild selected CRM services with restart approval, verify
health and controlled integration results, update .deployed_commit after success.

The live CRM has a SECOND nginx proxy: /opt/crm-test/frontend-nginx.conf is bind
mounted into crm-test-frontend. Apply deploy/nginx-frontend-inbound-redaction.patch
there too after backup; do not overwrite it with the repository's SPA-only nginx.conf.
The host patch is deploy/nginx-host-inbound-redaction.patch. These patches were built
from read-only live snapshots; compare current files again before applying.
After applying approved changes, validate host nginx -t AND docker exec crm-test-frontend
nginx -t; reload each only with explicit approval (docker exec crm-test-frontend nginx -s reload).
No nginx syntax validation or live reload has been performed here.

## Phase 2 rollout order and compatibility

1. Fetch remote tips again. If either advanced, rebase the respective two local
   product-only commits onto its current origin tip and rerun affected checks.
   Never overwrite teammates' commits or force push. Review the outgoing diff.
2. Deploy BOTH CRM phases first: compare /opt/crm-test files and back up runtime,
   both nginx configs and DB. Run the duplicate-link SELECT immediately before
   backend/migrations/20261013_integration_receipts_and_one_to_one.sql. The SELECT
   must return no rows; stop if it does. Apply SQL only with approval. No cleanup
   is performed by the migration. MySQL DDL autocommits: recovery requires the
   preserved schema/data backup, not a transaction rollback.
3. Copy only changed CRM files (including new model/service), preserve server env,
   compose and frontend-nginx files, rebuild backend/frontend under explicit restart
   approval, and validate health/schema. Update .deployed_commit after success.
   Apply/test/reload both nginx patches through the separately approved plan above.
4. CRM adds results:[{event_id,status,reason?,lead_id?,created?,updated?,replayed?}].
   All-skipped returns 422; ingestion failure returns 503; mixed accepted/skipped
   includes per-event results. Replays return stored outcomes without re-ingesting.
   Older senders can tolerate extra response fields; they will see new non-2xx skips.
5. Only after CRM is live, approve the Voice AI push. A push runs CI and restarts
   its backend automatically. Query recent (~30-minute) call_logs AND current active
   calls/bulk rows first. Stop if callers are active; coordinate a quiet window and
   ask users not to place calls for roughly three minutes after the push. Check the
   CI deployment migration/health results before allowing calls again.
6. Voice startup adds nullable claim_token/claim_until to outbox and webhook tables.
   These are five-minute renewable-by-new-owner-after-expiry leases. A sender claims
   one event immediately before sending, commits the claim first, and fences outcome
   writes by token. CRM receipts protect re-delivery after a network/crash ambiguity.
   No historical event is automatically reset from delivered to pending.
7. Only webhook targets whose URL path starts /api/integrations/inbound/ require an
   explicit per-event receipt. Other webhook destinations retain ordinary 2xx delivery
   semantics. Redirects remain disabled for both. Background retry requires auto_send enabled; manual Send now and its waiting counts
   work with auto_send off. Both paths require outbox.created_at strictly later than the webhook credential
   created_at, so configuring a webhook does not backfill pre-configuration history.
   Changes/rotation preserve the original cutoff; deleting/recreating configuration
   establishes a new cutoff. Manual Send now remains available with auto-send disabled.
8. Incoming webhooks without event_id or single-event Idempotency-Key retain legacy
   contact-upsert behavior and cannot guarantee replay protection. Document/send stable
   event IDs in every integration. Only accepted receipts persist. Skipped/failed reservations are removed in the
   same transaction, so corrections/config fixes can use the same event ID. Voice
   skipped results become terminal rejected; failed delivery retries stop after eight
   attempts at gave_up. Both terminal states retain the reason and require explicitly
   approved manual requeue; neither is included in automatic retry/waiting counts.
9. Rollback code only under restart approval. Leave additive columns/table/constraint
   in place unless separately approved; never delete receipts or reset queues as rollback.
   Do not replay until the separate reconciliation plan is reviewed and approved.

Approvals still required: product pushes (Voice push includes automatic deployment and
restart), CRM code copy/build/restart and SQL execution, host/downstream nginx config
application and reloads, inbound URL rotation and sender updates, any log deletion,
acknowledgement-triggering live tests, and the exact reconciliation payload corrections/
receipt seeding/requeue/replay batch. None were performed during this implementation.
