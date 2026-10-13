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
