# New workspace greeting setup

New manual workspace registrations return requires_workspace_setup=true. Google registration marks only newly provisioned workspaces; existing Google users return false. The frontend routes new owners to /settings?section=general&setup=1; existing password and Google sign-ins retain the dashboard route. No retroactive setup gate or migration is applied to existing workspaces.

Settings > General lets the owner confirm/save the business name, choose English or Tamil and play a sample, then Complete setup after playback ends. Editing the name or changing language invalidates the sample/completion state. Finish later is offered when audio generation fails; it does not claim successful audio review. The preview remains available in normal Settings for later use.

POST /tenants/me/greeting-preview is administrator-only, authenticated, IP-rate-limited to 5/minute, and accepts only language. Name is read from the authenticated tenant, never a client-supplied tenant/name. Existing build_greeting_instruction and configured Realtime model create the sample. The live configured Google/ElevenLabs/Sarvam speech session or native OpenAI voice is used. Mu-law 8kHz output is wrapped as PCM WAV for browser playback. Preview wording uses generic service-enquiry context; real customer/campaign/inbound greetings can differ. No live call prompt, provider configuration, dialing, queue or call quota is modified.

Generation is bounded to 45 seconds, 300 output tokens, 2400 text characters and 30 seconds of call-format audio. A process-local 5-minute/64-entry cache is keyed by tenant/name/language/voice. Failed responses are not cached. Browser requests are aborted and stale responses ignored after edits; blob URLs are revoked. No audio or credentials are written to public files.

2026-10-26 deployment prerequisite: live Google speech returned PermissionDenied with ErrorInfo reason BILLING_DISABLED. User explicitly chose to finish implementation and enable billing later. Do not substitute another voice or claim live greeting audio verification. The UI reports a safe service message and offers Finish later. Google Cloud project billing must be re-enabled for the configured Google TTS key before actual playback can be verified.

Realtime event flow checked against official OpenAI documentation: https://developers.openai.com/api/docs/guides/realtime-conversations . Existing model and voice settings preserved.
