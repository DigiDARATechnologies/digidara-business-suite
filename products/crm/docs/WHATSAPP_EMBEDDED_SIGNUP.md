# Guided CRM WhatsApp connection — implementation and release notes

## Scope
CRM admins can use Settings > Connect WhatsApp with the existing public Meta App ID
698441159664391 and Embedded Signup Configuration ID 1109732815045379. CRM-only
customers need no Automation login, subscription or chatbot agent. Manual setup stays
available inside Advanced setup. The implementation is local and off by default.

## Flow
1. An authenticated workspace admin with settings-update permission obtains a five-minute,
   single-use signup session. A shared DB rate bucket limits session creation.
2. CRM prepares Meta's SDK before the click so FB.login runs in the user's gesture.
   It accepts only exact Facebook origins and waits for both the auth code and account
   details, in either order. Cancellation, timeout and unmount clean up listeners.
3. The backend atomically consumes the session for that user and tenant, exchanges the
   one-time code, exchanges for a longer-lived token, checks token app/scopes/expiry and confirms the phone belongs to the WABA.
4. Unique CRM claims prevent an account/number from being attached to another workspace.
   Existing subscriptions elsewhere are rejected; no global Meta webhook is overwritten.
   For eligible new accounts, the backend registers the number with a generated PIN and
   subscribes that WABA to CRM's alternate callback. Reconnects retain the registration.
5. Tokens/PIN are encrypted at rest; only safe IDs, business name and display number are
   returned. Existing template/campaign services decrypt only for their tenant's calls.
6. The CRM callback verifies X-Hub-Signature-256 on raw bytes, resolves the WABA/number
   through the connection table and scopes campaign/template processing to that tenant.
   Existing forwarded bot webhook handling retains its prior behavior.

## Deployment prerequisites — do not push/deploy until approved
- Back up the CRM database and current release.
- Apply backend/migrations/20261023_whatsapp_embedded_signup.sql manually. This creates
  whatsapp_connections; existing integrations are not backfilled or removed. The migration
  must precede deployment because manual-save validation also checks managed connections.
- Set CRM_META_APP_SECRET securely from the approved app (never frontend or chat), a
  strong CRM_META_WEBHOOK_VERIFY_TOKEN, public IDs, and CRM_META_PUBLIC_URL.
- Prefer a dedicated CRM_META_TOKEN_KEY (Fernet key); otherwise encryption derives from
  existing SECRET_KEY. Preserve the chosen key in all backend/worker environments and
  backups. Key changes require re-encryption; do not rotate keys during this rollout.
- CRM_META_SIGNUP_ENABLED=1 enables the guided path only after prerequisites are ready.
- The public callback is /api/settings/whatsapp/webhook. It must be reachable over HTTPS;
  no change to Automation's global callback or existing subscriptions is authorized.
- Push the CRM product branch only after migration/configuration approval. CI auto-deploys.

## Limits and acceptance checks
- The initial flow is for CRM-only WABAs. An existing subscription (including Automation
  or another provider) is rejected, even if its token permits sending. Shared WABA/number
  routing is a separate explicitly linked feature. No existing subscriptions are deleted.
- Meta registration/subscription are external operations. Encrypted PIN and an ownership
  reservation are committed before registration; completed registration is persisted before
  subscribing. Retries after a confirmed registration skip that step. A registration timeout
  still needs Meta-side inspection because success may be unknown. Previous credentials are
  retained on failed connects; an unfinished reservation stays owned by the same workspace.
  It must not be deleted/reassigned without an explicit support recovery decision.
- Tokens are validated for expiry, but are not promised permanent. Reconnect when Meta
  revokes/expires access. Token expiry is recorded with the connection integration config.
- Account/template events may continue to use the app's default callback. CRM's existing
  template sync/refresh remains the source of template status until shared event routing
  is added. The alternate callback covers the account's messaging events.
- The implemented UI uses Meta's popup flow. An in-app browser that blocks popups should
  open CRM in a regular browser. Whitelisting /settings does not by itself implement a
  separate redirect-based OAuth continuation; that flow is not claimed tested here.
- Before release acceptance, use a consenting new customer/number to verify Meta login,
  number registration, callback verification, encrypted persistence, a template request,
  template approval, a campaign send and delivery/reply attribution. No such live tests
  or paid messages were performed during local development.

## Verification
15 focused backend tests passed, including user/tenant/expiry/replay checks, permission
and rate-limit gates, encryption, token scope/app validation, manual conflict protection,
account-level callback setup, signed webhook filtering and sanitized Graph failures.
Production frontend build passed. Mocked browser checks passed both callback orders,
malicious-origin rejection, cancellation/retry, collapsed manual fields, safe display
and mobile bounds. Existing setup-guide/Connected Products browser regression passed.
Full exact CRM unittest suite result is recorded below when complete.

Logging prerequisite: Meta's verification request includes hub.verify_token in its
query string. The prepared docs/NGINX_WHATSAPP_WEBHOOK.conf exact location bypasses
frontend access logs and disables access logging for that endpoint; ordinary upstream
error lines are suppressed there to avoid retaining the query. Install only with
approval, run nginx -t, then reload nginx after approval. This snippet has not been
installed or nginx-validated against the server. Backend Gunicorn's current default
configuration has no access logfile; retain that behavior or use a query-free format.

Final verification: python -m unittest discover -s tests -p "test_*.py" passed
596 tests in 443.532 seconds (exit 0) on the final runtime code. The first full run
caught the omitted base-schema table; schema.sql was corrected and five schema tests
passed, followed by the final full-suite pass. No tests were removed or relaxed.
The 15 signup-focused tests passed independently. Frontend production build and both
mocked browser scripts passed. Migration and Nginx snippet remain unexecuted.
All work is local; no push, deployment, Meta configuration update or live message send.

Rollout prerequisite: the public CRM Content-Security-Policy must allow https://connect.facebook.net in script-src and https://www.facebook.com plus https://web.facebook.com in frame-src. Preserve existing Razorpay sources. The server backup, migration, encrypted-token key configuration and exact webhook logging location were applied and nginx -t passed on 2026-10-23 before deployment.
