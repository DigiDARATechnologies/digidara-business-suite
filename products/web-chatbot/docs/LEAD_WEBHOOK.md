# External lead webhook

Workspace owners/admins: Dashboard > CRM connection > Lead webhook. Paste the public HTTPS receiver URL and Save. A signing secret is returned only on initial setup, destination change, or explicit rotation. Store it in the receiver securely.

Automatic delivery polls every 30 seconds for new leads created after configuration. It sends lead.added on capture (including email-only leads), and lead.updated when a stored conversation summary changes its message count. Payloads contain workspace/event IDs plus contact fields, channel, pipeline stage, classification and summary. No raw chat history, provider credentials or private custom fields are included. Existing leads are not backfilled automatically (timestamp boundary has one-second database precision). Send now selects Hot/Warm/Cold/unrated/not-chatted groups, queues up to 100 previously unsent leads, and runs independently of the automatic toggle. Repeat to queue the next batch.

The external queue never changes crm_synced_at or CRM outbox status. Settings and delivery history are tenant scoped. URL and signing secret are encrypted with the existing WHATSAPP_TOKEN_ENCRYPTION_KEY. Removing the webhook cancels pending attempts; changing destination starts a new queue generation, so old payloads do not go to the new destination.

POST headers:
- Content-Type: application/json
- X-DigiDARA-Timestamp: Unix seconds
- X-DigiDARA-Signature: sha256= followed by HMAC-SHA256(secret, timestamp + "." + exact raw UTF-8 request body)
- X-DigiDARA-Event: lead.added / lead.updated / webhook.test
- Idempotency-Key: stable event ID across retries

Receiver: verify HMAC using constant-time comparison, check timestamp freshness (e.g. five minutes), deduplicate Idempotency-Key, durably accept before returning 2xx. HTTP 2xx acknowledges delivery; redirects and errors are failures. At-least-once delivery means a lost HTTP acknowledgement can produce a repeat event.

Up to eight attempts with 1/2/4/8/16/32/60 minute backoff; exhausted attempts remain visible. HTTP timeout10 seconds, no redirects, no environment proxy, public HTTPS URL validation at setup and every request. Test delivery is limited to five per minute per workspace. Network responses and URLs are not persisted in error fields.

Migration: alembic upgrade head (0045_lead_webhook). Only two feature tables are added. Application lifespan starts/stops the worker. Rollback the code/images first; retain feature tables for audit history. No live receiver configured and no real lead payload sent during implementation validation.
