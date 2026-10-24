# CRM delivery-status relay

Deploy the CRM receiver first, then Automation. No Meta subscription/callback changes and no database migration are required.
Set operator-only CRM_WHATSAPP_STATUS_URL=https://crm.digidaraaibusiness.com/api/campaigns/meta-status-events on the Automation backend to enable; blank disables. The destination is allowlisted. CRM_META_APP_SECRET must match Automation META_APP_SECRET for the shared approved Meta app. Never copy customer tokens or log signed payloads.

Automation relays the original bytes and Meta signature only for payloads containing statuses signed by its shared app. Customer-owned apps are not relayed. CRM authenticates the bytes and processes status events only; inbound chats stay with Automation. CRM matches stored provider message IDs and checks the workspace's WABA and phone ID. Unknown messages are acknowledged and ignored. Existing event deduplication prevents repeated updates.

An unavailable/rejecting CRM returns a 503 to Meta before any inbound-message claims or reply jobs. This lets Meta retry; a mixed payload's inbound processing is also deferred until CRM recovers. Delivery is dependent on Meta's retry window; this is not a separate durable queue. Alerts should monitor relay warnings. Disabling the relay restores prior inbound behavior but stops CRM tracking.

Old discarded events cannot be reconstructed here. After rollout, use a consenting test number once; verify accepted followed by delivered/read or a provider failure code. Do not replay or resend previous campaign messages automatically. Keep raw status payloads and customer numbers out of logs.

Local validation: six relay/order tests and existing WhatsApp regressions; CRM receiver tests cover signatures, account isolation, duplicate events, provider failure details, and no inbound reply processing. No real WhatsApp messages sent.
