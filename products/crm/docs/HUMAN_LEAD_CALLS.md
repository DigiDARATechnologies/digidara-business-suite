# CRM Call Lead — local implementation and rollout notes

Status: implemented on `crm_latest`; deployment approved on 31 October 2026. The server VERSION marker identifies the deployed release. No paid calls or OpenAI requests were made during implementation.

## Behavior

The lead drawer's **Call Lead** action calls the assigned staff member first. Once that leg answers, Plivo XML dials the lead, bridges the conversation and records it in stereo WAV. The initiating manager is recorded separately from the assigned staff snapshot. CRM does not call the Voice AI endpoint or connect an AI greeting, Realtime session, or browser microphone.

The server obtains both destinations from CRM records, validates workspace membership and active assignment, normalizes telephone numbers, and blocks opted-out leads. `User.phone` is the current staff contact field; staff must enter their company calling number there. Existing lead access rules apply: administrators can access their workspace's leads, other roles only their assigned leads, with the existing communication-send permission required for call actions. No new cross-workspace access is granted.

A durable database reservation and UUID idempotency key prevent overlapping calls for a lead or staff member. An ambiguous provider timeout retains the reservation and does not automatically redial. Answer callbacks recheck opt-out and staff activation before returning Dial XML. Signed callbacks track both legs separately. Busy, no-answer and failed attempts are not displayed as completed conversations.

The drawer locks its close button, Escape and backdrop while status is active. Status is polled from CRM, not inferred from a browser timer. Refresh/reopen restores the active call; browser closure does not end it. End Call requests termination of both known legs (or the queued staff request). Completion requires a provider callback/CDR or affirmative pending-request cancellation. Network/provider uncertainty shows a recovery message; after persistent network failures the user can explicitly leave the view without claiming the phone call ended. Duplicate-call protection remains on the server.

There is one timeline card per attempt, updated from its database record. It retains historical assigned-staff and initiator names. Recording and AI processing statuses are independent of the telephone outcome. Playback is authenticated, scoped to current lead access and sent with `private, no-store`; provider URLs and credentials are never returned to the browser. Deleting a lead is blocked during an active call; completed attempts retain snapshots with a detached lead reference.

## Recording analysis

Only a signed recording-ready callback with a positive duration queues a job. A call-ended callback does not queue analysis. The worker verifies the recording's account metadata and call UUID before downloading from an exact allowlisted HTTPS hostname, without redirects or credential forwarding. The server account's current recording host was checked read-only: `aps1.media.plivo.com`.

Recordings are private PCM WAV, capped at 128 MB. Transcription uploads are split into WAV chunks below the API upload limit. Tamil, English and mixed-language text is retained. Stereo channels are **not** attributed to staff/lead until a live channel-mapping test provides evidence. The transcript is labelled accordingly. Analysis explicitly treats transcript text as untrusted data and uses a strict output schema for summary, requirements, interest, objections, unanswered questions, commitments, disposition, agreed actions, recommendations and supported follow-up wording. It never changes stage, score or schedules follow-ups.

Jobs have database-backed leases and four automatic attempts with backoff. Successful audio download/transcription survives later analysis failures. A communication-authorized user can manually retry failed analysis. The worker logs generic errors only, not audio, transcript, provider URLs or API credentials. Back up private storage and define recording/transcript retention with the workspace owner.

## Verified provider configuration

- User-selected caller ID: **+91 8031727125**. A read-only Plivo account lookup confirmed it is owned and voice-enabled.
- Reuse the `PLIVO_AUTH_ID` and `PLIVO_AUTH_TOKEN` from `/opt/voice-ai-test/.env` securely in the CRM backend environment during an approved rollout. Do not paste secrets in chat, Git or frontend variables.
- Voice AI currently uses another default `PLIVO_FROM_NUMBER`. Leave that setting unchanged. CRM uses its own `CRM_CALL_CALLER_ID`.
- Reuse CRM's existing backend `OPENAI_API_KEY`. No Voice AI/CRM database sharing is introduced.
- Model defaults verified against official OpenAI documentation on 31 October 2026: `gpt-transcribe` and `gpt-4.1-mini`; both are separately configurable. Confirm the account has access before rollout.

## Rollout (not executed)

1. Back up CRM/database. Install backend requirements, including pinned `plivo==4.63.0`.
2. Apply `backend/migrations/20261031_human_lead_calls.sql` **before** starting the updated application. It creates one new table; it does not change existing leads. Keep it if rolling application code back, so call history is preserved.
3. Merge `human-calls.env.example` into CRM's private environment. Transfer only the two Plivo credential values from Voice AI; do not import its entire environment. Set explicit approved CRM tenant IDs in `CRM_CALL_TENANT_IDS`. Keep `CRM_CALL_ENABLED=false` until the rollout is approved. No tenant is enabled by default.
4. Set `CRM_CALL_PUBLIC_URL=https://crm.bizdara.com` and `CRM_CALL_CALLER_ID=+918031727125`. Expose `/api/call-webhooks/*` through the existing HTTPS API proxy without login redirects. Preserve POST bodies and signature headers. Signature verification always uses the configured public origin, never an untrusted forwarded Host. Drain active calls before changing this origin or Plivo credentials.
5. Mount `CRM_CALL_RECORDING_DIR` as persistent **private** storage in both backend and worker. Never expose it as an Nginx/static upload directory. Grant only the CRM process access. Confirm the account's exact recording storage host if it differs from the verified default.
6. Add a separately supervised process/container running `python run_lead_calls.py`, same CRM database/environment/storage as the backend. Run one reconciliation worker per installation; processing jobs also have atomic leases. Do not use an ephemeral web-request thread. The worker never initiates telephone calls.
7. Build frontend, restart approved services and enable only the approved tenant IDs after configuration checks. Existing active-call reservations must be reconciled before retrying.
8. Perform an explicitly authorized paid test: staff answers first, then lead rings; both voices recorded; either hangup disconnects bridge; End Call terminates both; busy/no-answer does not ring the lead when staff is unavailable. Check caller-ID/KYC/India outbound route approval, account balance and recording notification requirements with the account owner. Do not alter existing inbound Plivo applications for this outbound workflow.

## Recovery and limitations

- A provider POST that times out **before any request/call identifier or callback is received** cannot be safely matched by guessing phone numbers, because the account is shared with Voice AI. The attempt remains unconfirmed and blocks a second dial. Support must identify the request in Plivo, verify it ended and repair its reservation under a controlled procedure. The drawer offers an explicit leave-view recovery; it never falsely completes the call. Normal known-ID calls reconcile against provider CDR end times.
- Recording-ready webhook loss does not fabricate an audio-ready state. A recording can remain pending; investigate provider callback delivery. Webhook replay is idempotent. Plivo's own recording retention is finite; private stored copies require an application retention policy.
- Stereo capture is requested, but left/right person mapping and audibility require a live test. Participant-specific commitments remain empty unless the conversation explicitly establishes attribution.
- Browser tests use mocked APIs. Real PSTN bridging, live signature delivery through the proxy, stereo mapping, approved caller ID routing and paid OpenAI account/model access remain live-test prerequisites.

## Tests

From backend: `python -m unittest tests.test_human_lead_calls -v` and `python -m unittest discover -s tests -p 'test_*.py'` with SQLite test configuration. The new suite uses mocked providers and no paid external requests.

Frontend: `npm ci && npm run build`. For the isolated browser regression harness, install Playwright locally without changing package manifests (`npm install --no-save --package-lock=false @playwright/test`), run Vite on `127.0.0.1:5178`, then `node tests/lead-call.browser.mjs`. It uses a separate headless Chrome profile and intercepts every API call. It verifies dismissal lock, Escape/backdrop, refresh, network loss and confirmed completion unlock.

## Official references

- https://www.plivo.com/docs/voice/api/calls
- https://www.plivo.com/docs/voice/xml/routing
- https://www.plivo.com/docs/voice/xml/record
- https://www.plivo.com/docs/voice/api/recordings
- https://www.plivo.com/docs/voice/concepts/signature-validation
- https://developers.openai.com/api/docs/guides/speech-to-text
- https://developers.openai.com/api/docs/models/gpt-4.1-mini

## Verification results — 31 October 2026

- Full backend suite: **648 tests passed**, partitioned by test class across four independent SQLite processes (135 + 162 + 199 + 152). The earlier serial run found the schema-contract issue; that definition was fixed before the passing full rerun.
- Final focused rerun after provider-rejection handling: **29 tests passed** (24 human-call tests plus 5 schema-contract tests).
- Frontend production build: passed.
- Headless browser regression: passed dismissal locking, Escape/backdrop, refresh restoration, network uncertainty and confirmed-completion unlock. Every API call was intercepted; no telephone calls were made.
- `git diff --check`: passed. Credentials were not copied into source or returned by application APIs.
- Server inspection was read-only: confirmed account ownership/voice enablement of `+918031727125` and the current recording hostname. No Plivo application, CRM environment, production record, service or deployment was modified.
- Verification logs: `outputs/crm-call-lead-20261031/verification` in the main workspace. Code remains in the separate local `crm_latest` worktree at `C:\Users\ranje\Desktop\digidara-crm-call-lead`.
