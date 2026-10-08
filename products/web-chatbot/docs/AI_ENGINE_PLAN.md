<!--
AI ENGINE PLAN  (written before any code was changed)

What is duplicated today across the four channels
-------------------------------------------------
Each of routers/chat.py (website + dashboard test chat), whatsapp.py, messenger.py and
instagram.py re-implements the same reply pipeline, with small drifts:

  1. conversation lookup/creation            -> _get_or_create_conversation (shared, in chat.py)
  2. saving the visitor message              -> 4 copies
  3. lead get-or-create                      -> 4 copies (WhatsApp also pre-fills the phone + CRM enqueue)
  4. per-message lead extraction LLM call    -> _update_lead_intelligence (website, WA, IG, MSG)
  5. required-lead-field gate that DROPS     -> _missing_required_lead_fields (4 copies)
     knowledge retrieval
  6. history load / retrieval-query build    -> _load_history, _build_retrieval_query
  7. knowledge retrieval                     -> _retrieve_knowledge (embeds query + concatenates the old
                                                answer into it = the cancellation-policy bug)
  8. system prompt                           -> _build_system_prompt (scripted "I don't have that
                                                information yet..." sentences, "cannot transfer to a human")
  9. credit check + LLM call + error mapping -> 4 copies (website maps to HTTP errors, others swallow)
 10. saving the agent message + billing      -> 4 copies (record_usage)
 11. handoff trigger by keyword matching     -> handoff.requests_handoff in Messenger/Instagram only
 12. WhatsApp keyword opt-out                -> "cancel/end/quit" also treated as opt-out
 13. sending the reply                       -> per channel (kept per channel)

What changes
------------
 * backend/ai_engine.py is the single place that does 2-10: load history, pick knowledge (full context
   or retrieval with an LLM query rewrite), build the prompt, call the LLM with two tools
   (save_lead, request_human_agent), run tool calls, bill every call, save messages, return the reply.
   A streaming variant shares the same prepare/finalize code.
 * Channels keep ONLY their own webhook verification, tenant routing, idempotency, opt-out compliance
   and the outbound send. Meta webhooks answer 200 immediately and reply in a background task, with a
   short debounce so a burst of messages is answered once, and a natural reply for non-text messages.
 * Dashboard "Test chat" goes through the same engine and can simulate any channel.
 * The widget no longer runs a scripted lead Q&A; the first message goes straight to the engine.
 * Knowledge: heading-aware chunking, replace-on-reupload, shared (all-channels) sources, reindex tool.
 * No keyword/rule-based handoff, no scripted fallback sentences; behaviour comes from principles in the
   system prompt and from the two tools.

Untouched on purpose: billing_service (metering/Razorpay), auth, payments.
-->

# AI engine plan

See the comment block above. Implementation notes, new environment variables, migrations and the reindex
command are summarised in the final report of the change; the eval harness lives in
`backend/tests/eval/run_eval.py`.

## Result

* One engine (`backend/ai_engine.py`) now answers on the website, WhatsApp, Instagram and Messenger.
* `python backend/tests/eval/run_eval.py --mode both --repeat 3` (real model, all four channels, 14 scenarios):
  **50/50 in full-context mode and 50/50 in forced-retrieval mode**, every scenario passing on all 3 repeats.
* Run it after any change to `prompt_builder.py`, `knowledge_service.py` or the chunker.

## Operations

```sh
# apply the new schema (also runs automatically when the backend container starts)
docker compose exec backend alembic upgrade head

# re-chunk / re-embed existing knowledge with the new heading-aware chunker
docker compose exec -w /app backend python -m scripts.reindex_knowledge --all
# or replace one source from a local file
docker compose exec -w /app backend python -m scripts.reindex_knowledge --agent-id <id> --source "faq.txt" --from-file /app/faq.txt
```
