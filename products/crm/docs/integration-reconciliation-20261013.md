# Tenant 42 to CRM tenant 7 reconciliation ? 13 October 2026

Read-only queries and the deployed normalization/custom-field validator were used. No ingestion, acknowledgements or replay occurred.

Ten events have exact integration_lead_received activity evidence. Thirty have no matching tenant-7 identity or activity and all thirty reproduce `Course Name is required` under the current deployed validator. The old sender discarded HTTP response bodies, so the historical rejection reason cannot be proved from a saved receipt.

The required field is a custom select: `cf_a84dc151d00744b69ef504032ae4590d` in form `course_enquiry`. Populating the ordinary `course_name` field does not satisfy this custom select. No missing-phone or identity-conflict failure was reproduced for these thirty.

All 40 signed lead requests returned HTTP 200 in retained nginx logs. An all-skipped CRM response was still HTTP 200. Existing accepted leads were updated, hence those also returned HTTP 200.

| Outbox row | Event ID | CRM lead | Exact activity | Finding |
|---|---|---|---|---|
| 307 | voice.call.completed:295 | not found | not found | reproduced skip: Course Name is required |
| 309 | voice.call.completed:296 | not found | not found | reproduced skip: Course Name is required |
| 311 | voice.call.completed:297 | 127 | 2734 | accepted evidence |
| 313 | voice.call.completed:298 | 127 | 2735 | accepted evidence |
| 315 | voice.call.completed:299 | not found | not found | reproduced skip: Course Name is required |
| 317 | voice.call.completed:300 | not found | not found | reproduced skip: Course Name is required |
| 319 | voice.call.completed:301 | not found | not found | reproduced skip: Course Name is required |
| 321 | voice.call.completed:302 | not found | not found | reproduced skip: Course Name is required |
| 323 | voice.call.completed:303 | not found | not found | reproduced skip: Course Name is required |
| 325 | voice.call.completed:304 | not found | not found | reproduced skip: Course Name is required |
| 327 | voice.call.completed:305 | not found | not found | reproduced skip: Course Name is required |
| 328 | voice.call.completed:306 | not found | not found | reproduced skip: Course Name is required |
| 330 | voice.call.completed:308 | not found | not found | reproduced skip: Course Name is required |
| 332 | voice.call.completed:307 | not found | not found | reproduced skip: Course Name is required |
| 334 | voice.call.completed:309 | not found | not found | reproduced skip: Course Name is required |
| 336 | voice.call.completed:310 | not found | not found | reproduced skip: Course Name is required |
| 338 | voice.call.completed:311 | not found | not found | reproduced skip: Course Name is required |
| 340 | voice.call.completed:312 | not found | not found | reproduced skip: Course Name is required |
| 342 | voice.call.completed:313 | not found | not found | reproduced skip: Course Name is required |
| 344 | voice.call.completed:314 | not found | not found | reproduced skip: Course Name is required |
| 346 | voice.call.completed:315 | 1132 | 2736 | accepted evidence |
| 347 | voice.call.completed:316 | 99 | 2737 | accepted evidence |
| 349 | voice.call.completed:317 | 127 | 2738 | accepted evidence |
| 351 | voice.call.completed:318 | not found | not found | reproduced skip: Course Name is required |
| 353 | voice.call.completed:319 | 99 | 2739 | accepted evidence |
| 355 | voice.call.completed:320 | not found | not found | reproduced skip: Course Name is required |
| 357 | voice.call.completed:322 | not found | not found | reproduced skip: Course Name is required |
| 359 | voice.call.completed:321 | not found | not found | reproduced skip: Course Name is required |
| 361 | voice.call.completed:323 | not found | not found | reproduced skip: Course Name is required |
| 363 | voice.call.completed:324 | not found | not found | reproduced skip: Course Name is required |
| 365 | voice.call.completed:325 | not found | not found | reproduced skip: Course Name is required |
| 366 | voice.call.completed:326 | not found | not found | reproduced skip: Course Name is required |
| 368 | voice.call.completed:327 | not found | not found | reproduced skip: Course Name is required |
| 370 | voice.call.completed:328 | 179 | 2740 | accepted evidence |
| 372 | voice.call.completed:329 | 179 | 2741 | accepted evidence |
| 374 | voice.call.completed:330 | not found | not found | reproduced skip: Course Name is required |
| 376 | voice.call.completed:331 | not found | not found | reproduced skip: Course Name is required |
| 377 | voice.call.completed:332 | 127 | 2742 | accepted evidence |
| 379 | voice.call.completed:333 | 1132 | 2743 | accepted evidence |
| 381 | voice.call.completed:334 | not found | not found | reproduced skip: Course Name is required |

## Replay proposal ? approval required

1. Deploy CRM receipt/mapping migration and application first, then Voice AI acceptance/claim code. Recheck the live link and this reconciliation immediately before replay.
2. Do not requeue the ten accepted events. If an approved audit needs to reprocess all events, first seed receipts ONLY for the ten exact accepted events using their original event IDs and lead IDs; do not invent accepted receipts for the thirty missing events.
3. For the thirty missing events, agree the correct custom Course Name option per contact. Use the stable active `opt_?` select identifier, not free text. Prepare an explicit mapping file in protected storage, and dry-validate all rows read-only. Do not disable required fields or guess courses.
4. Back up both DBs and affected payload rows. With approval, add verified custom_fields values to ONLY the thirty listed events, preserve event_id/external_id, and reset only those exact rows to pending with retry/claim state cleared. CRM now persists only accepted receipts. Corrected skipped/failed events reuse the same original event_id; no versioned ID or receipt deletion is needed. Voice status rejected/gave_up requires an explicitly approved manual requeue, even after the CRM configuration is corrected.
5. Replay through the normal signed CRM outbox path, not the general webhook; the webhook creation cutoff must not be bypassed by rewriting historical created_at. Pilot one authorized event through CRM Sync Voice AI, check accepted receipt, expected lead, notes/activity and assignee, then process approved small batches. Acknowledgement sending for genuinely new leads is an existing side effect: approve it or separately configure it before replay.
6. Stop on rejected/failed/gave_up results; reconcile per-event receipts, not only HTTP status. Verify all approved events map to tenant 7 and no accepted event was re-updated. Keep audit evidence and original payload backups.

One-to-one preflight on the live CRM: zero duplicate (crm_tenant_id, source_system) groups and zero duplicate (source_system, source_tenant_id) groups. Rerun immediately before applying the migration.
