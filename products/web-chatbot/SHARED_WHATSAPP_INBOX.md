# Shared WhatsApp inbox (2026-10-28)

CRM reads existing and new Automation WhatsApp conversations through POST /internal/crm/whatsapp-inbox. No history copy, new Meta subscription, or database migration is needed. Automation remains the sole automatic reply owner; this API is read-only and cannot send messages. CRM admins link the workspaces with the existing connect-code flow and configure the identical Phone Number ID in CRM. Mere membership in the same Meta app never grants access.

Security: service API key plus a protocol-specific HMAC over timestamp and exact body; 60-second timestamp bound; caller-selected URLs prohibited; redirects disabled; exact tenant/agent/channel/phone ownership filters; staff views filtered to CRM-owned contacts. Lists and histories are paginated and bounded. Repeated signed reads are intentionally idempotent and cannot write or trigger an AI reply. The CRM proxy resolves tenant and number from server configuration, not browser input. Separate /api/conversations dashboard login rules are unchanged.

Status relay allows only the exact old/new CRM status endpoints and preserves Meta signature bytes. An unrelated endpoint or redirect is rejected.

Verification: 408 pytest tests and 22 subtests passed locally. New security tests cover same-visitor cross-tenant access, wrong number, missing authentication, expired/tampered signatures, cross-protocol replay, invalid pagination/phone input, duplicate reads and oversized request rejection. CRM-side permission tests and deployment smoke results are recorded in its shared-inbox report. Initial unittest discovery did not execute pytest database fixtures; the proper pytest full suite passed. No dependency or secret was added.

Scope: CRM displays Automation customer, AI and human messages. Replies/handoffs remain in Automation. CRM campaign analytics/message logs remain the CRM sending history; this change does not mirror CRM-origin campaign messages into Automation. There is no background polling worker or new webhook recipient. Refresh reads current data, and Load older messages retrieves older pages.

Security hardening: private conversation responses are no-store; malformed non-ASCII credential headers are rejected rather than raising a server error. Corrupt cross-tenant message rows and other channels are excluded; history pagination tested without overlapping pages.
