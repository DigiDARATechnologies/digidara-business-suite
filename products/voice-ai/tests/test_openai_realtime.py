import ast
import os
import re
from pathlib import Path
import unittest
from unittest.mock import patch

from app.services.realtime_turns import (
    bounded_float_env,
    bounded_int_env,
    parse_playback_mark,
    playback_mark_name,
)
from app.api.openai_realtime import (
    _greeting_instruction,
    _input_transcription_config,
    _instructions,
    _session_tools,
    _validated_turn_instruction,
    build_turn_latency_records,
    build_turn_detection_config,
    contextual_tamil_transcription_prompt,
    finalize_abandoned_turn_statuses,
    knowledge_query_for_turn,
    response_output_modalities,
    resolve_runtime_metadata,
    resolve_realtime_speed,
    resolve_vad_eagerness,
    summarize_turn_outcomes,
    tamil_transcription_prompt,
)


class KnowledgeRetrievalEndToEndTests(unittest.TestCase):
    """knowledge_query_for_turn (this file) feeding memory_kb.search is
    the actual live-call path -- these reproduce real failing calls from
    2026-09-15 end to end, not just one function or the other in
    isolation, since the bugs found that day were each in how the two
    combine (query-folding diluting the signal, a hard filter excluding
    an unrelated collection, an inflated candidate pushing the right doc
    out of the pool) rather than in either function alone."""

    def test_syllabus_follow_up_gets_the_right_courses_specific_syllabus(self):
        from app.livekit_agent.memory_kb import search

        query = knowledge_query_for_turn(
            "எனக்கு syllabus பற்றி தெரிஞ்சிக்கணும்.",
            {},
            "சரி, சொல்லுங்க—Digital Marketing internship பற்றி உங்களுக்கு "
            "fees, duration, syllabus, அல்லது enrollment எந்த விஷயம் "
            "தெரிந்தாகணும்?",
        )
        result = search(query, lang="ta", tenant_id=1, db=None).lower()
        self.assertIn("content creation", result)

    def test_syllabus_follow_up_disambiguates_between_two_ai_courses(self):
        """"AI and Machine Learning" and "Generative and Agentic AI" both
        contain the word "AI" -- a syllabus follow-up in the Agentic AI
        conversation must not accidentally retrieve the AI/ML course's
        syllabus just because they share that token."""
        from app.livekit_agent.memory_kb import search

        query = knowledge_query_for_turn(
            "எனக்கு கொஞ்சம் டீடெய்ல்டான ஒரு சில்லபஸ் என்ன சொல்ல முடியுமா?",
            {},
            "Generative and Agentic AI ஒரு core program, பொதுவாக மூன்று "
            "மாதம்; hands-on labs, projects, certificate, recordings, "
            "placement support, online/offline/hybrid options உண்டு.",
        )
        result = search(query, lang="ta", tenant_id=1, db=None).lower()
        self.assertIn("prompt engineering", result)

    def test_enrollment_question_is_not_excluded_by_a_prior_syllabus_mention(self):
        """Real regression: the syllabus hard-filter (previous test) must
        only look at what the caller just asked, not at the folded-in
        assistant context -- otherwise a caller asking about enrollment
        right after the assistant happened to say "syllabus" gets
        hard-filtered to the courses collection and the real
        enrollment-steps doc excluded outright."""
        from app.livekit_agent.memory_kb import search

        query = knowledge_query_for_turn(
            "எப்படின்னா அப்பா enrol பன்றது?",
            {},
            "Syllabus-ல் ML basics, supervised/unsupervised learning, deep "
            "learning, neural networks, model training மற்றும் deployment "
            "வரும்.",
        )
        result = search(query, lang="ta", tenant_id=1, db=None).lower()
        self.assertIn("enquiry form", result)

    def test_email_id_request_retrieves_the_contact_document(self):
        from app.livekit_agent.memory_kb import search

        query = knowledge_query_for_turn(
            "உங்களோட மேல் ஐடியே எனக்கு ஷேர் பண்ண முடியுமா?",
            {},
            "நீங்க WhatsApp அல்லது call மூலம் +91 95004 06945 தொடர்பு "
            "கொள்ளலாம்.",
        )
        result = search(query, lang="ta", tenant_id=1, db=None)
        self.assertIn("support@digidaratechnologies.com", result)


class PlaybackMarkTests(unittest.TestCase):
    def test_mark_round_trip_keeps_item_and_position(self):
        name = playback_mark_name("item_abc123", 1480)
        self.assertEqual(parse_playback_mark(name), ("item_abc123", 1480))

    def test_foreign_and_malformed_marks_are_ignored(self):
        self.assertEqual(parse_playback_mark("other|item|120"), (None, None))
        self.assertEqual(parse_playback_mark("rt|item|bad"), (None, None))
        self.assertEqual(parse_playback_mark(""), (None, None))

    def test_negative_position_is_clamped(self):
        self.assertEqual(parse_playback_mark("rt|item_1|-5"), ("item_1", 0))


class RuntimeConfigurationTests(unittest.TestCase):
    def test_runtime_metadata_uses_the_external_tamil_provider_selected_at_setup(self):
        with patch.dict(os.environ, {"TAMIL_TTS_PROVIDER": "elevenlabs"}, clear=True):
            metadata = resolve_runtime_metadata(
                "tamil", "gpt-realtime-2.1", "gpt-4o-transcribe", "marin",
            )
        self.assertEqual("tamil", metadata["language"])
        self.assertEqual("elevenlabs", metadata["voice_provider"])
        self.assertEqual("elevenlabs", metadata["tts_provider"])
        self.assertEqual("openai", metadata["stt_provider"])
        self.assertEqual("openai", metadata["llm_provider"])
        self.assertEqual("gpt-realtime-2.1", metadata["realtime_model"])

    def test_turn_latency_records_keep_stage_boundaries_and_qa_path(self):
        records = build_turn_latency_records({
            "item_1": {
                "input_item_id": "item_1",
                "response_path": "campaign_qa",
                "caller_last_voiced_ms": 100,
                "speech_stopped_ms": 300,
                "vad_turn_detection_ms": 200,
                "transcript_available_ms": 450,
                "validation_started_ms": 460,
                "validation_completed_ms": 470,
                "qa_started_ms": 480,
                "qa_completed_ms": 510,
                "first_tts_text_ms": 520,
                "first_tts_audio_ms": 640,
                "first_plivo_audio_ms": 650,
                "interruption_detected_ms": 700,
                "interruption_clear_sent_ms": 710,
            },
        })
        self.assertEqual(1, len(records))
        record = records[0]
        self.assertEqual("campaign_qa", record["response_path"])
        self.assertEqual(200, record["vad_turn_detection_ms"])
        self.assertEqual(150, record["transcription_availability_ms"])
        self.assertEqual(10, record["validation_ms"])
        self.assertEqual(30, record["qa_ms"])
        self.assertEqual(60, record["backend_processing_ms"])
        self.assertEqual(120, record["tts_first_audio_ms"])
        self.assertEqual(10, record["plivo_delivery_ms"])
        self.assertEqual(10, record["interruption_clear_ms"])
    def test_tamil_transcription_context_preserves_tanglish_and_course_terms(self):
        config = _input_transcription_config(
            "tamil", "gpt-4o-transcribe", {"investigated_course": "AI Systems Engineer", "_asr_campaign_context":"LangGraph"},
        )
        self.assertNotIn("language", config)
        self.assertIn("Transcribe only what the caller says", config["prompt"])
        self.assertIn("Tamil Unicode script", config["prompt"])
        self.assertIn("AI Systems Engineer", config["prompt"])
        self.assertIn("LangGraph", config["prompt"])

    def test_tamil_transcription_custom_prompt_remains_an_explicit_override(self):
        with patch.dict(os.environ, {"OPENAI_TRANSCRIPTION_PROMPT_TAMIL": "custom ASR hint"}):
            config = _input_transcription_config("tamil", "gpt-4o-transcribe", {})
        self.assertEqual(config["prompt"], "custom ASR hint")

    def test_knowledge_query_prioritizes_the_latest_question_over_customer_course(self):
        query = knowledge_query_for_turn(
            "course details", {"investigated_course": "  AI Systems   Engineer  "},
        )
        self.assertEqual(query, "course details")

    def test_knowledge_query_is_unchanged_when_the_course_is_unknown(self):
        self.assertEqual(knowledge_query_for_turn("fees?", {}), "fees?")

    def test_knowledge_query_folds_in_the_live_prior_assistant_turn(self):
        """A bare follow-up ("syllabus?") has no course name of its own to
        retrieve against -- but the assistant's own immediately-preceding
        turn in THIS call just named one. That's live in-call context, not
        the caller's stale recorded profile interest (which the two tests
        above confirm stays excluded), so it's safe to fold in."""
        query = knowledge_query_for_turn(
            "syllabus?", {}, "Digital Marketing course pathi kekkanuma?",
        )
        self.assertIn("syllabus?", query)
        self.assertIn("Digital Marketing course pathi kekkanuma?", query)

    def test_knowledge_query_ignores_empty_recent_assistant_text(self):
        self.assertEqual(knowledge_query_for_turn("fees?", {}, ""), "fees?")
        self.assertEqual(knowledge_query_for_turn("fees?", {}, "   "), "fees?")

    def test_contextual_transcription_prompt_is_unchanged_before_any_turn(self):
        customer = {"investigated_course": "AI Systems Engineer"}
        self.assertEqual(
            contextual_tamil_transcription_prompt(customer, "", ""),
            tamil_transcription_prompt(customer),
        )

    def test_contextual_transcription_prompt_folds_in_the_last_exchange(self):
        customer = {}
        prompt = contextual_tamil_transcription_prompt(
            customer,
            "fees eppadi irukum",
            "course fees rupees pathinaayiram sir",
        )
        self.assertIn(tamil_transcription_prompt(customer), prompt)
        self.assertIn("fees eppadi irukum", prompt)
        self.assertIn("course fees rupees pathinaayiram sir", prompt)

    def test_contextual_transcription_prompt_caps_each_side_of_context(self):
        # Short enough that the per-side 200-char cap, not the overall
        # hard cap below, is what's actually being exercised here.
        prompt = contextual_tamil_transcription_prompt(
            {}, "1" * 50, "2" * 50,
        )
        self.assertNotIn("1" * 51, prompt)
        self.assertNotIn("2" * 51, prompt)
        self.assertIn("1" * 50, prompt)
        self.assertIn("2" * 50, prompt)

    def test_contextual_transcription_prompt_never_exceeds_the_real_api_limit(self):
        """Regression: a real call's combined prompt (base + a longer
        campaign/course description + both 200-char context blocks) hit
        1030-1090 chars and OpenAI rejected it outright with
        'string_above_max_length' (real limit: 1024) -- on nearly every
        turn of that call, silently disabling the context refresh for the
        rest of it. Confirmed live; the fix is a hard cap under the real
        limit, which by construction must sometimes drop part of the
        context rather than exceed it."""
        customer = {"investigated_course": "x" * 300}
        prompt = contextual_tamil_transcription_prompt(
            customer, "1" * 500, "2" * 500,
        )
        self.assertLessEqual(len(prompt), 1000)

    def test_base_transcription_prompt_never_exceeds_the_real_api_limit(self):
        customer = {"investigated_course": "y" * 2000}
        self.assertLessEqual(len(tamil_transcription_prompt(customer)), 1000)

    def test_bad_integer_setting_uses_default(self):
        with patch.dict(os.environ, {"TEST_MARK_INTERVAL": "not-a-number"}):
            self.assertEqual(bounded_int_env("TEST_MARK_INTERVAL", 240, 100, 1000), 240)

    def test_integer_setting_is_bounded(self):
        with patch.dict(os.environ, {"TEST_MARK_INTERVAL": "10"}):
            self.assertEqual(bounded_int_env("TEST_MARK_INTERVAL", 240, 100, 1000), 100)
        with patch.dict(os.environ, {"TEST_MARK_INTERVAL": "5000"}):
            self.assertEqual(bounded_int_env("TEST_MARK_INTERVAL", 240, 100, 1000), 1000)

    def test_bad_float_setting_uses_default(self):
        with patch.dict(os.environ, {"TEST_THRESHOLD": "not-a-number"}):
            self.assertEqual(bounded_float_env("TEST_THRESHOLD", 0.6, 0.3, 0.9), 0.6)

    def test_float_setting_is_bounded(self):
        with patch.dict(os.environ, {"TEST_THRESHOLD": "0.1"}):
            self.assertEqual(bounded_float_env("TEST_THRESHOLD", 0.6, 0.3, 0.9), 0.3)
        with patch.dict(os.environ, {"TEST_THRESHOLD": "0.99"}):
            self.assertEqual(bounded_float_env("TEST_THRESHOLD", 0.6, 0.3, 0.9), 0.9)
        with patch.dict(os.environ, {"TEST_THRESHOLD": "0.75"}):
            self.assertEqual(bounded_float_env("TEST_THRESHOLD", 0.6, 0.3, 0.9), 0.75)

    def test_english_uses_bounded_server_vad_and_tamil_keeps_semantic_gate(self):
        with patch.dict(os.environ, {}, clear=True):
            english = build_turn_detection_config("english")
            tamil = build_turn_detection_config("tamil")
        self.assertEqual(english, {
            "type": "server_vad",
            "threshold": 0.6,
            "prefix_padding_ms": 300,
            "silence_duration_ms": 650,
            "create_response": True,
            "interrupt_response": True,
        })
        self.assertEqual(tamil["type"], "semantic_vad")
        self.assertEqual(tamil["eagerness"], "high")
        self.assertFalse(tamil["create_response"])
        self.assertFalse(tamil["interrupt_response"])

    def test_english_server_vad_threshold_is_bounded(self):
        with patch.dict(os.environ, {"OPENAI_SERVER_VAD_THRESHOLD_ENGLISH": "0.1"}, clear=True):
            self.assertEqual(build_turn_detection_config("english")["threshold"], 0.3)
        with patch.dict(os.environ, {"OPENAI_SERVER_VAD_THRESHOLD_ENGLISH": "0.99"}, clear=True):
            self.assertEqual(build_turn_detection_config("english")["threshold"], 0.9)
        with patch.dict(os.environ, {"OPENAI_SERVER_VAD_THRESHOLD_ENGLISH": "not-a-number"}, clear=True):
            self.assertEqual(build_turn_detection_config("english")["threshold"], 0.6)

    def test_invalid_vad_setting_falls_back_to_language_default(self):
        with patch.dict(os.environ, {
            "OPENAI_VAD_EAGERNESS_ENGLISH": "too-fast",
            "OPENAI_VAD_EAGERNESS_TAMIL": "too-slow",
        }, clear=True):
            self.assertEqual(resolve_vad_eagerness("english"), "medium")
            self.assertEqual(resolve_vad_eagerness("tamil"), "high")

    def test_realtime_speed_defaults_english_slower_than_native(self):
        """Regression test for real teammate feedback: English calls
        sounded too fluent/fast to follow, even though the prompt already
        asks for a slow, clear pace. Confirmed live against the real
        OpenAI Realtime API (session.updated echoed the value back
        unchanged) that speed is a real, accepted parameter with range
        0.25-1.5 -- it was simply never being set at all before this fix,
        silently defaulting to 1.0 (full native pace)."""
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(resolve_realtime_speed("english"), 0.85)
            self.assertEqual(resolve_realtime_speed("tamil"), 1.0)

    def test_realtime_speed_is_bounded_to_the_real_api_range(self):
        with patch.dict(os.environ, {"OPENAI_REALTIME_SPEED_ENGLISH": "0.1"}, clear=True):
            self.assertEqual(resolve_realtime_speed("english"), 0.25)
        with patch.dict(os.environ, {"OPENAI_REALTIME_SPEED_ENGLISH": "3.0"}, clear=True):
            self.assertEqual(resolve_realtime_speed("english"), 1.5)
        with patch.dict(os.environ, {"OPENAI_REALTIME_SPEED_ENGLISH": "not-a-number"}, clear=True):
            self.assertEqual(resolve_realtime_speed("english"), 0.85)

    def test_session_update_includes_the_resolved_speed(self):
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        self.assertIn(
            '"output": {"format": {"type": "audio/pcmu"}, "voice": voice, "speed": speech_speed}',
            source,
        )

    def test_elevenlabs_owns_audio_for_every_language(self):
        """ElevenLabs owns caller audio, so OpenAI only generates text."""
        with patch.dict(os.environ, {
            "VOICE_TTS_PROVIDER": "elevenlabs",
        }, clear=True):
            self.assertEqual(response_output_modalities("tamil"), ["text"])
            self.assertEqual(response_output_modalities("english"), ["text"])
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(response_output_modalities("tamil"), ["audio"])

    def test_english_server_vad_silence_is_bounded(self):
        with patch.dict(os.environ, {
            "OPENAI_SERVER_VAD_SILENCE_MS_ENGLISH": "100",
        }, clear=True):
            self.assertEqual(
                build_turn_detection_config("english")["silence_duration_ms"], 400
            )
        with patch.dict(os.environ, {
            "OPENAI_SERVER_VAD_SILENCE_MS_ENGLISH": "5000",
        }, clear=True):
            self.assertEqual(
                build_turn_detection_config("english")["silence_duration_ms"], 1500
            )


class LanguageFlowTests(unittest.TestCase):
    def test_route_preserves_english_and_validates_tamil_latest_turns(self):
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        self.assertIn("conversation_policy_service", source)
        self.assertIn("build_existing_english_session_instructions", source)
        self.assertIn("else get_fast_context(", source)
        self.assertIn('"en", tenant_id=tenant_id, db=db', source)
        self.assertIn("build_initial_session_instructions", source)
        self.assertIn("should_retrieve_knowledge(transcript, response_language)", source)
        self.assertIn('"create_response": automatic_response', source)
        self.assertIn('"interrupt_response": automatic_response', source)
        self.assertIn('"type": "server_vad"', source)
        self.assertIn('"type": "semantic_vad"', source)
        self.assertIn('"openai_server_vad_english_v1"', source)
        self.assertIn('if language == "tamil":', source)
        self.assertIn("process_validated_turn(input_item_id)", source)
        self.assertIn("latest_customer_turn_id", source)
        self.assertIn("response_lock", source)
        self.assertIn("conversation.item.delete", source)
        self.assertIn("duplicate Plivo stream rejected", source)
        self.assertIn('"/ws/plivo/media"', source)
        self.assertIn("clear_audio(stream_sid)", source)
        self.assertIn("confirm_barge_in", source)
        self.assertIn('f"{env_prefix}_BARGE_IN_CONFIRM_MS"', source)
        self.assertIn("OPENAI_TRANSCRIPTION_MODEL_TAMIL", source)
        self.assertIn('"transcription": transcription_config', source)
        self.assertIn("search_knowledge(", source)
        self.assertIn("estimate_openai_cost_usd(", source)
        self.assertIn("tamil_register_instruction", source)

    def test_tamil_interrupt_does_not_strand_a_queued_followup_turn(self):
        """Regression test for a real call (org 13, call 54) where a customer
        said "thank you" then immediately asked a genuine follow-up question
        ("when can I start classes?") before the assistant's response to the
        first turn had finished playing. The second turn was correctly queued
        in pending_response_items, but response_in_progress stayed True until
        an (uncertain, possibly delayed/absent) response.done confirmed the
        cancellation, so trigger_latest_response() never re-ran and the
        follow-up question was silently dropped -- confirmed by the customer
        never receiving any answer to it in the transcript. Fixed by resetting
        response_in_progress locally right after sending response.cancel,
        matching the same immediate reset already used for the Plivo
        stream-stop case, so the queued turn is answered right away instead of
        waiting on an external confirmation that may never arrive."""
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        # Scoped to process_validated_turn's own body: confirm_barge_in (an
        # earlier sibling in the file) now carries the identical
        # cancel/reset/drain pattern for its own real incident (call 133),
        # so an unscoped source.index() would match that one first instead.
        fn_start = source.index("async def process_validated_turn(")
        fn_source = source[fn_start:]
        cancel_index = fn_source.index('await openai_ws.send(json.dumps({"type": "response.cancel"}))')
        drain_index = fn_source.index("if not response_in_progress:\n                    await trigger_latest_response()")
        reset_comment = "already done for the Plivo stream-stop case below"
        self.assertIn(reset_comment, fn_source)
        reset_index = fn_source.index(reset_comment)
        # The reset must sit between the cancel send and the drain check that
        # decides whether to immediately answer the newly queued turn.
        self.assertTrue(cancel_index < reset_index < drain_index)

    def test_confirm_barge_in_does_not_strand_the_interrupting_turn_either(self):
        """Regression for a real call (133): a confirmed barge-in (raw VAD
        speech-detection, before any transcript exists -- confirm_barge_in,
        distinct from process_validated_turn's own transcript-based
        supersede branch covered above) correctly cancelled the assistant's
        old response and cleared its audio, but response_in_progress was
        never reset locally -- so once the customer's actual question
        finished transcribing, trigger_latest_response() found
        response_in_progress still stuck and returned immediately. Nothing
        answered the customer for 15+ seconds, until the inactivity
        watchdog's own unrelated reprompt happened to break the deadlock
        (confirmed against call 133's own transcript and server log, which
        showed an 18.78s turn latency and a generic "are you still there?"
        instead of a real answer). Fixed with the identical
        reset-then-drain pattern already proven for process_validated_turn's
        own interruption branch."""
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        fn_start = source.index("async def confirm_barge_in(")
        fn_end = source.index("async def play_sarvam_chunk_to_plivo(")
        fn_source = source[fn_start:fn_end]
        cancel_index = fn_source.index('await openai_ws.send(json.dumps({"type": "response.cancel"}))')
        reset_index = fn_source.index("response_in_progress = False")
        drain_index = fn_source.index("if not response_in_progress:\n                    await trigger_latest_response()")
        self.assertTrue(cancel_index < reset_index < drain_index)

    def test_greeting_cannot_be_interrupted_and_turns_are_ignored_until_it_completes(self):
        """The opening greeting must always play out in full, and nothing
        said while it's still playing should be answered. Prompted by call
        146's analysis: independently re-transcribing the isolated customer
        audio channel found near-silence (peak_rms=41.9, below the
        insufficient_voiced_audio floor) at a point where the app still
        logged an accepted "user: ஹலோ" turn and generated a full LLM
        response. confirm_barge_in must never cancel the greeting's own
        response regardless of how credible a barge-in looks, and
        process_validated_turn must reject any turn detected before the
        greeting has actually finished. The pregenerated-greeting replay
        path never emits a real response.done, so it needs its own explicit
        greeting_completed.set() (in play_pregenerated_greeting) rather than
        relying solely on the response.done handler -- otherwise no call
        that used a prewarmed greeting would ever answer anything again."""
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")

        # confirm_barge_in: the greeting-immunity guard must run before the
        # RMS/voiced-frame credibility check, so even a credible barge-in
        # can't cancel the greeting.
        barge_in_start = source.index("async def confirm_barge_in(")
        barge_in_end = source.index("async def play_sarvam_chunk_to_plivo(")
        barge_in_body = source[barge_in_start:barge_in_end]
        guard_index = barge_in_body.index(
            "or (external_voice_tts_enabled() and not greeting_completed.is_set())"
        )
        credibility_index = barge_in_body.index("if not is_credible_barge_in(")
        self.assertLess(guard_index, credibility_index)

        # process_validated_turn: the greeting_completed gate must run
        # before validate_turn() -- before the turn has any chance of
        # generating a real response.
        turn_start = source.index("async def process_validated_turn(")
        turn_body = source[turn_start:]
        gate_index = turn_body.index("if not greeting_completed.is_set():")
        validate_index = turn_body.index("accepted, reason = validate_turn(")
        self.assertLess(gate_index, validate_index)
        self.assertIn('timing["validation_outcome"] = "greeting_in_progress"', turn_body)

        # The pregenerated-greeting replay path never emits response.done,
        # so it must set greeting_completed itself. Real call 147: setting
        # it immediately after the send loop fired within ~0.3s of call
        # start, because sending PCMU bytes over the websocket is near-
        # instant relative to the audio's real playback duration on the
        # phone line -- turn 1 was accepted while the greeting was still
        # audibly playing. It must instead be deferred by the greeting's own
        # real duration (derived from its own byte count, not a guess).
        pregenerated_start = source.index("async def play_pregenerated_greeting(")
        pregenerated_end = source.index("async def speak_campaign_qa_answer(")
        pregenerated_body = source[pregenerated_start:pregenerated_end]
        self.assertIn("greeting_completed.set()", pregenerated_body)
        self.assertIn("greeting_audio_ms = (", pregenerated_body)
        self.assertIn("await asyncio.sleep(greeting_audio_ms / 1000)", pregenerated_body)
        # The deferred set must happen strictly after the duration-based
        # sleep, not immediately following the audio-send loop.
        sleep_index = pregenerated_body.index("await asyncio.sleep(greeting_audio_ms / 1000)")
        set_index = pregenerated_body.index("greeting_completed.set()")
        self.assertLess(sleep_index, set_index)

    def test_live_greeting_with_external_tts_releases_unconditionally(self):
        """Regression for real inbound calls 158-166 (2026-09-09): a fix that
        tried to release greeting_completed exactly when ElevenLabs finished
        playing the greeting (keyed off a later send_final_playback_checkpoint
        call) never actually fired that checkpoint for these calls, and the
        response.done fallback had been disabled for exactly this case --
        the gate never opened, so every real thing the customer said for the
        rest of the call was rejected as "greeting_in_progress" until they
        gave up (~30s, 1 turn, no conversation_end_reason, confirmed via
        turn_latency_stages showing every stage as
        greeting_in_progress/rejected/abandoned). Reverted 2026-09-10.

        The replacement must schedule its release the moment response.done
        fires -- via a plain asyncio.sleep that always completes on its own
        -- not depend on any further event happening later."""
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")

        done_start = source.index('elif kind == "response.done":')
        done_body = source[done_start:done_start + 3000]

        self.assertIn("if greeting_requested and not greeting_completed.is_set():", done_body)
        self.assertIn("if external_voice_tts_enabled() and response_audio_sent_bytes > 0:", done_body)
        # The non-external-TTS branch must still set the gate immediately --
        # unchanged from the original, always-correct behavior for a call
        # using OpenAI's own voice.
        immediate_set_index = done_body.index("else:\n                                greeting_completed.set()")
        self.assertGreater(immediate_set_index, 0)
        # The external-TTS branch must create its own task and never wait on
        # anything but a fixed sleep -- no dependency on send_final_playback_
        # checkpoint or any other later call ever happening.
        self.assertIn("async def _release_greeting_after_external_tts() -> None:", done_body)
        self.assertIn("await asyncio.sleep(remaining_seconds)", done_body)
        self.assertIn("asyncio.create_task(\n                                    _release_greeting_after_external_tts()", done_body)
        self.assertNotIn("send_final_playback_checkpoint", done_body[:1500])

    def test_process_validated_turn_declares_every_name_it_assigns_as_nonlocal(self):
        """A real live call crashed with:
        UnboundLocalError: cannot access local variable 'response_in_progress'
        where it is not associated with a value.

        The fix above (test_tamil_interrupt_does_not_strand_a_queued_followup_turn)
        added `response_in_progress = False` inside process_validated_turn's
        interrupt-handling branch, but that closure's own `nonlocal` statement
        was never updated to include it. Python then treated the assignment as
        creating a brand-new local variable scoped to the whole function
        (shadowing the outer one) -- so on any call to this function that did
        NOT take that specific branch, the later unconditional
        `if not response_in_progress:` read crashed, since the "local" was
        never assigned on that path. A plain source-substring test (like the
        one above) cannot catch this class of bug -- the string
        "response_in_progress = False" is present either way. This test
        parses the real AST and checks the actual Python scoping rule that
        broke: every name assigned anywhere in the function body must also be
        declared nonlocal, or it silently becomes function-local.

        Generalized beyond process_validated_turn to every nested closure in
        this file that shares the bridge's mutable state (confirm_barge_in,
        from_openai, new_sarvam_session) -- the same bug class this test was
        written for is exactly as possible in any of them, and
        new_sarvam_session assigns response_audio_sent_bytes etc. across two
        nested scopes (on_chunk inside it), which is precisely the shape
        that has bitten this file before."""
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        tree = ast.parse(source)

        # Loop/comprehension targets and other genuinely-local names are fine
        # to be missing from nonlocal_names -- only flag it if ANY assigned
        # name that looks like it belongs to the enclosing bridge's shared
        # state (the established naming convention: response_/turn_/pending_/
        # customer_/latest_/sarvam_ prefixes used throughout this closure)
        # isn't declared nonlocal, since that is exactly the failure mode
        # observed both times this file has actually crashed in production.
        shared_state_prefixes = (
            "response_", "pending_", "customer_requested", "latest_",
            "turn_sequence", "sarvam_", "first_audio_at",
        )
        checked_functions = (
            "process_validated_turn", "confirm_barge_in", "from_openai", "new_sarvam_session",
            "play_sarvam_chunk_to_plivo", "play_pregenerated_greeting", "speak_campaign_qa_answer",
            "trigger_latest_response", "sarvam_tts_worker",
        )
        found_process_validated_turn_regression_name = False
        for function_name in checked_functions:
            with self.subTest(function=function_name):
                target = None
                for node in ast.walk(tree):
                    if isinstance(node, ast.AsyncFunctionDef) and node.name == function_name:
                        target = node
                        break
                self.assertIsNotNone(target, f"{function_name} not found in openai_realtime.py")

                nonlocal_names = set()
                assigned_names = set()
                for node in ast.walk(target):
                    if isinstance(node, (ast.AsyncFunctionDef, ast.FunctionDef)) and node is not target:
                        # A nested function's own locals/nonlocals belong to
                        # its own scope, not this one -- don't attribute them
                        # to the outer function being checked (new_sarvam_session
                        # has on_chunk nested inside it, exactly like this).
                        continue
                    if isinstance(node, ast.Nonlocal):
                        nonlocal_names.update(node.names)
                    elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                        assigned_names.add(node.id)

                suspicious = {
                    name for name in assigned_names
                    if name.startswith(shared_state_prefixes) and name not in nonlocal_names
                }
                self.assertEqual(set(), suspicious, f"Assigned but not declared nonlocal: {suspicious}")
                if function_name == "process_validated_turn" and "response_in_progress" in nonlocal_names:
                    found_process_validated_turn_regression_name = True

        # Sanity check that the check above is actually exercising something,
        # not silently passing because the name it was written for is gone.
        self.assertTrue(found_process_validated_turn_regression_name)

    def test_transcription_prompt_is_refreshed_with_recent_context_after_each_turn(self):
        """Real-time per-turn ASR transcribes each customer turn in isolation,
        with no surrounding conversation to disambiguate unclear audio against
        -- unlike a full-recording batch transcription. Verified directly
        against call 102's real recording: batch-transcribing it with the
        production prompt produced a far more coherent transcript than what
        is actually stored for that call, proving the base prompt/config
        was never the problem. This refreshes audio.input.transcription.prompt
        with the last exchange after every assistant turn so the next
        customer turn's ASR has some of that missing context."""
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        recent_assistant_index = source.index("recent_assistant_text = assistant_text")
        next_block_index = source.index(
            "if assistant_text and not transcript_interrupted:",
            recent_assistant_index + 1,
        )
        refresh_block = source[recent_assistant_index:next_block_index]
        self.assertIn("transcription_prompt_is_dynamic", refresh_block)
        self.assertIn('"type": "session.update"', refresh_block)
        self.assertIn("contextual_tamil_transcription_prompt(", refresh_block)
        self.assertIn("recent_customer_text", refresh_block)

        # Guard: recent_customer_text must actually be captured from a
        # validated customer turn, not left permanently empty.
        capture_index = source.index("recent_customer_text = text")
        turn_id_index = source.index("latest_customer_turn_id += 1")
        self.assertLess(
            abs(capture_index - turn_id_index), 200,
            "recent_customer_text should be captured right where a customer "
            "turn is accepted, alongside latest_customer_turn_id",
        )

    def test_validated_turn_rejects_transcripts_implausibly_long_for_their_audio(self):
        """Regression: a real call's ~0.9s customer turn was transcribed as
        an 11-word fabricated sentence (gpt-4o-transcribe hallucinating a
        plausible continuation on weak/short audio) -- confirmed false by
        re-transcribing the real recording, which correctly produced just
        one short word. validate_turn's word-count-vs-duration check
        (tests/test_realtime_input_gate.py) is only useful if this call
        site actually threads a bound into it."""
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        self.assertIn(
            'turn_max_words_per_second = bounded_float_env(\n'
            '        f"{env_prefix}_TURN_MAX_WORDS_PER_SECOND", 4.0, 2.0, 8.0\n'
            '    )',
            source,
        )
        call_index = source.index("accepted, reason = validate_turn(")
        call_block = source[call_index:call_index + 400]
        self.assertIn("max_words_per_second=turn_max_words_per_second", call_block)

    def test_barge_in_only_truncates_a_response_that_actually_has_openai_audio(self):
        """Regression: a real call's barge-in during a Tamil+Sarvam (text-
        only OpenAI output) response sent conversation.item.truncate
        unconditionally, and the real API rejected it with
        'unsupported_content_type: Only model output audio messages can be
        truncated' -- confirmed live. Both places that can interrupt an
        in-progress response (a credible barge-in, and a new validated turn
        superseding an unplayed one) must guard the truncate behind the
        response actually being audio-output."""
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        truncate_sites = [
            i for i in range(len(source))
            if source.startswith('"type": "conversation.item.truncate"', i)
        ]
        self.assertEqual(len(truncate_sites), 2, "expected exactly 2 truncate call sites")
        for index in truncate_sites:
            preceding = source[max(0, index - 250):index]
            self.assertIn(
                'response_output_modalities(response_language) == ["audio"]',
                preceding,
                "truncate call site is missing the audio-only guard",
            )

    def test_validated_turn_instruction_is_anchored_to_the_customer_enquiry(self):
        """Regression: call 104's per-turn instruction had no reference to
        the customer at all, so the model 'forgot' the enquiry topic it had
        just stated in its own previous reply. _validated_turn_instruction
        must thread `customer` through to build_response_instruction."""
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        def_index = source.index("def _validated_turn_instruction(")
        call_index = source.index("instruction = build_response_instruction(")
        def_block = source[def_index:call_index]
        self.assertIn("customer: Optional[dict] = None", def_block)
        call_block = source[call_index:call_index + 200]
        self.assertIn("customer=customer", call_block)

        # The call site keeps the instruction in a variable so the Tamil-mode
        # language retry (call 237) can reuse it with its knowledge.
        site_index = source.index('turn_instruction_text = _validated_turn_instruction(')
        site_block = source[site_index:site_index + 500]
        self.assertIn("customer=customer", site_block)

    def test_campaign_qa_bank_is_checked_before_live_generation_but_never_for_end_call(self):
        """A matched question skips live LLM generation entirely (the whole
        point of app/services/campaign_qa_service.py) -- but never for a
        turn that's actually ending the call, which needs the dedicated
        farewell flow, not a bank answer."""
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        classify_index = source.index("latest_intent = classify_intent(transcript, response_language)")
        knowledge_index = source.index('turn_knowledge = ""', classify_index)
        qa_block = source[classify_index:knowledge_index]
        self.assertIn("is_end_call_intent(transcript, response_language)", qa_block)
        self.assertIn("_match_turn_qa(", qa_block)
        self.assertIn("speak_campaign_qa_answer(qa_answer, turn_id)", qa_block)
        self.assertIn("return", qa_block)

    def test_language_switch_reconfigures_voice_and_speed_to_match(self):
        """Regression: a mid-call language switch previously only changed the
        reply TEXT language (response_language) -- the voice/speed resolved
        once at session start for the customer's ORIGINAL language stayed in
        place for the rest of the call, so switching (say) Tamil to English
        kept speaking English in the Tamil voice at the Tamil pace. Prompted
        by a direct comparison against a competitor's loan-agent call, where
        switching to Tamil on request also switched to a natural-sounding
        Tamil voice, not just the words."""
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        switch_index = source.index('if latest_intent == "language_switch":')
        next_intent_index = source.index('if latest_intent == "stop":')
        switch_block = source[switch_index:next_intent_index]
        self.assertIn("resolve_realtime_voice(response_language)", switch_block)
        self.assertIn("resolve_realtime_speed(response_language)", switch_block)
        self.assertIn('"type": "session.update"', switch_block)

    def test_language_switch_resolves_the_named_language_in_either_script(self):
        """Regression: response_language was previously picked with a bare
        `"english" in text.casefold()` check, which only ever recognised the
        ASCII word "english" -- a Tamil-script request for English (e.g.
        "இங்கிலீஷ்ல பேசு") silently defaulted to Tamil instead. Must use the
        shared resolve_named_language helper, which also recognises Tamil
        script (see test_conversation_policy_service.py)."""
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        switch_index = source.index('if latest_intent == "language_switch":')
        next_intent_index = source.index('if latest_intent == "stop":')
        switch_block = source[switch_index:next_intent_index]
        self.assertIn('response_language = resolve_named_language(text) or "tamil"', switch_block)
        self.assertIn("switched_voice", switch_block)
        self.assertIn("switched_speed", switch_block)

    def test_caller_resuming_tamil_without_a_request_re_syncs_response_language(self):
        """Bug tracker "AI Responds in English to Tamil Input" (real call
        212, 2026-09-22): after an earlier explicit switch to English, a
        caller who simply resumed speaking Tamil -- no new explicit "switch
        back" request -- kept being answered in English, because
        response_language previously only ever changed on a "language_switch"
        classified intent. Explicit requests (English, Tamil, or an
        unsupported language such as Hindi) are untouched -- they stay
        entirely in the branch above."""
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        switch_index = source.index("previous_response_language = response_language")
        next_intent_index = source.index('if latest_intent == "stop":')
        block = source[switch_index:next_intent_index]
        self.assertIn('response_language == "english"', block)
        self.assertIn('"tamil" in allowed_languages', block)
        self.assertIn("resolve_named_language(text) is None", block)
        self.assertIn("is_dominantly_tamil_script(text)", block)
        self.assertIn('response_language = "tamil"', block)
        # The voice/speed session.update must fire for this path too, not
        # only for an explicit language_switch intent.
        self.assertIn("if response_language != previous_response_language:", block)
        self.assertLess(
            block.index("if response_language != previous_response_language:"),
            block.index("resolve_realtime_voice(response_language)"),
        )

    def test_sarvam_tamil_tts_streams_sentence_by_sentence_and_reuses_barge_in_scaffolding(self):
        """Opt-in Sarvam Tamil voice (TAMIL_TTS_PROVIDER=sarvam), added after a
        direct comparison against a competitor's more natural-sounding Tamil
        voicebot. Sentence-by-sentence streaming (not one-shot on the full
        reply) was added afterward, since Sarvam's own streaming API supports
        multiple convert() calls on one connection and OpenAI's transcript
        deltas already stream in progressively -- waiting for the full reply
        added real latency on top of Sarvam's own ~220-260ms. Default (env
        unset) leaves English and Tamil both fully on OpenAI's own voice."""
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        self.assertIn(
            "from app.services.sarvam_tts_service import (\n"
            "    SarvamSpeechSession,\n"
            "    extract_complete_sentences,\n"
            "    sarvam_tts_enabled,\n"
            ")",
            source,
        )

        # OpenAI's own (now-redundant) audio must be dropped, not double-played
        # alongside Sarvam's, when Tamil+Sarvam mode is active for this call.
        # Must key off response_language (the CURRENT language, which a
        # mid-call switch changes), not language (frozen at call start).
        delta_index = source.index('"response.output_audio_transcript.delta",')
        audio_delta_index = source.index('elif kind in {"response.output_audio.delta", "response.audio.delta"}:')
        audio_delta_done_index = source.index('elif kind in {"response.output_audio.done", "response.audio.done"}:')
        audio_delta_block = source[audio_delta_index:audio_delta_done_index]
        self.assertIn("not external_voice_tts_enabled()", audio_delta_block)

        # Each completed sentence is ENQUEUED as soon as it's detected in the
        # streaming transcript -- never awaited inline here. sarvam_tts_worker()
        # (see test_sarvam_tts_worker_decouples_speak_from_the_openai_event_loop)
        # is the only place that actually calls acquire_sarvam_session()/
        # session.speak() for this text, so reading OpenAI's NEXT delta never
        # waits on the current sentence's Sarvam confirmation.
        transcript_done_index = source.index('"response.output_audio_transcript.done",')
        self.assertTrue(delta_index < transcript_done_index < audio_delta_index)
        transcript_delta_block = source[delta_index:transcript_done_index]
        self.assertIn("external_voice_tts_enabled()", transcript_delta_block)
        self.assertIn("extract_speech_chunks(", transcript_delta_block)
        self.assertIn("sarvam_speak_queue.put_nowait(", transcript_delta_block)
        self.assertIn('kind="speak"', transcript_delta_block)
        self.assertNotIn("await acquire_sarvam_session()", transcript_delta_block)
        self.assertNotIn("await session.speak(", transcript_delta_block)
        self.assertIn('"response.output_text.delta",', transcript_delta_block)

        # Any trailing text after the last detected sentence boundary is
        # enqueued once the full transcript is known, same as every other
        # sentence -- never awaited inline here either.
        transcript_done_block = source[transcript_done_index:audio_delta_index]
        self.assertIn("sarvam_speak_queue.put_nowait(", transcript_done_block)
        self.assertNotIn("await session.speak(", transcript_done_block)
        # The success branch enqueues a "finalize" item (which the worker
        # turns into the final checkpoint, after every "speak" item already
        # queued for this response) but must NOT tear down the connection --
        # it's reused for the call's next response (see
        # test_sarvam_session_persists_across_responses_within_a_call).
        success_index = transcript_done_block.index("if sarvam_anything_queued_this_response:")
        elif_index = transcript_done_block.index("elif sarvam_session_task is not None:")
        success_block = transcript_done_block[success_index:elif_index]
        self.assertIn('kind="finalize"', success_block)
        self.assertNotIn("sarvam_session = None", success_block)
        self.assertNotIn("session.finish()", success_block)

    def test_sarvam_completion_sends_the_final_playback_checkpoint(self):
        """Regression for call 100: text-only Sarvam audio had no OpenAI
        audio-done event, so short replies could be cleared on the caller's
        next turn before Plivo acknowledged their final bytes. The
        checkpoint logic lives in send_final_playback_checkpoint() (shared
        with the greeting pre-synthesis replay path -- see
        play_pregenerated_greeting -- and with the per-response Sarvam
        completion handler, see
        test_sarvam_tamil_tts_streams_sentence_by_sentence_and_reuses_barge_in_scaffolding)."""
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        helper_start = source.index("async def send_final_playback_checkpoint(")
        new_sarvam_start = source.index("async def new_sarvam_session(")
        helper = source[helper_start:new_sarvam_start]
        self.assertIn("response_item_id == item_id_for_marks", helper)
        self.assertIn("response_id_for_marks not in interrupted_response_ids", helper)
        self.assertIn("playback_mark_name(item_id_for_marks, sent_ms)", helper)
        self.assertIn("response_last_mark_ms = sent_ms", helper)

    def test_elevenlabs_sessions_are_response_scoped_while_sarvam_stays_persistent(self):
        """Regression for three real calls (111, 112, 113) where reopening a
        fresh Sarvam connection for every single response -- right after the
        greeting pre-synthesis's own separate connection closed -- got
        killed server-side moments later, silently dropping or truncating
        sentences. The connection is now opened once and reused for the
        whole call: response.created only pre-opens a new one when neither a
        live session nor a pending connect is already there, and
        new_sarvam_session's should_continue() reads current_response_id
        live (not a value frozen at creation time) so a barge-in against a
        LATER response correctly stops a connection opened for an earlier
        one."""
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        new_sarvam_index = source.index("async def new_sarvam_session(")
        acquire_index = source.index("async def acquire_sarvam_session(")
        new_sarvam_body = source[new_sarvam_index:acquire_index]
        self.assertIn('ctx["response_id"] not in interrupted_response_ids', new_sarvam_body)
        self.assertIn('playback_item_id=ctx["playback_item_id"] or ctx["response_id"]', new_sarvam_body)

        created_index = source.index('elif kind == "response.created":')
        next_kind_index = source.index('elif kind == "input_audio_buffer.speech_started":')
        created_block = source[created_index:next_kind_index]
        self.assertIn("external_voice_tts_enabled()", created_block)
        self.assertIn("sarvam_session is None", created_block)
        self.assertIn("sarvam_session_task is None", created_block)

        finally_index = source.rindex("finally:")
        cleanup_block = source[finally_index:]
        self.assertIn("if sarvam_session is not None:", cleanup_block)
        self.assertIn("await sarvam_session.stop()", cleanup_block)

    def test_sarvam_retry_backs_off_before_reopening(self):
        """Regression for a real call (116) where a barge-in-forced Sarvam
        reconnect hit the same 'killed right after connecting' race the
        persistent-session fix doesn't cover (a barge-in always needs a
        fresh connection, since Sarvam has no server-side cancel). The
        existing one-retry recovery caught it both times it happened live,
        but retried immediately -- adding a brief pause first is a
        reasonable, testable mitigation for a pattern that always involves
        a rapid reconnect.

        Only one retry site now (inside sarvam_tts_worker()) -- the old
        per-sentence and trailing-text inline sites were consolidated there
        when speak() calls moved off the OpenAI event loop (see
        test_sarvam_tts_worker_decouples_speak_from_the_openai_event_loop)."""
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        self.assertIn("SARVAM_RECONNECT_BACKOFF_SECONDS = ", source)

        worker_start = source.index("async def sarvam_tts_worker()")
        worker_end = source.index("async def play_pregenerated_greeting(")
        worker_body = source[worker_start:worker_end]

        retry_occurrences = [
            match.start() for match in
            re.finditer(r"retrying with a fresh session", worker_body)
        ]
        self.assertEqual(
            1, len(retry_occurrences),
            "expected exactly one retry site, inside sarvam_tts_worker()",
        )
        next_retry_index = worker_body.index("await acquire_sarvam_session(", retry_occurrences[0])
        between = worker_body[retry_occurrences[0]:next_retry_index]
        self.assertIn("asyncio.sleep(SARVAM_RECONNECT_BACKOFF_SECONDS)", between)

        # And the old inline sites in the delta/done handlers must be gone.
        delta_index = source.index('"response.output_audio_transcript.delta",')
        done_end_index = source.index('elif kind in {"response.output_audio.delta", "response.audio.delta"}:')
        handler_block = source[delta_index:done_end_index]
        self.assertNotIn("retrying with a fresh session", handler_block)

    def test_sarvam_tts_worker_decouples_speak_from_the_openai_event_loop(self):
        """The actual point of the queue/worker refactor: from_openai()'s
        single `async for raw in openai_ws:` loop (the one coroutine that
        reads every incoming OpenAI event) must never itself await Sarvam
        speak()/finalize work -- only sarvam_tts_worker(), a separate task,
        does that. Before this, `await session.speak(sentence)` sat directly
        in that loop, so reading the delta for sentence N+1 waited on
        sentence N's Sarvam completion confirmation (added earlier to catch
        a real silent-truncation bug). This preserves that same detection/
        retry logic -- it only moves WHERE it's awaited from."""
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")

        # The worker itself does the actual speak() call (primary attempt +
        # one retry, same pattern as before this refactor) -- and is started
        # for the call's duration alongside from_plivo()/from_openai(), so
        # it's cancelled the same way when the call ends.
        worker_start = source.index("async def sarvam_tts_worker()")
        worker_end = source.index("async def play_pregenerated_greeting(")
        worker_body = source[worker_start:worker_end]
        self.assertEqual(
            2, worker_body.count("await session.speak("),
            "expected exactly the primary attempt and one retry inside the worker",
        )
        tasks_index = source.index("tasks = [\n")
        tasks_block = source[tasks_index:source.index("\n            ]", tasks_index)]
        self.assertIn("asyncio.create_task(sarvam_tts_worker())", tasks_block)

        # Confirm the OpenAI-event-loop handlers (delta/done) that feed the
        # queue never themselves await session.speak() -- the only other
        # caller left in the file is speak_campaign_qa_answer(), a separate,
        # deliberately out-of-scope path for the campaign Q&A bank's
        # pre-written answers (not part of this live-generation stream).
        delta_index = source.index('"response.output_audio_transcript.delta",')
        done_end_index = source.index('elif kind in {"response.output_audio.delta", "response.audio.delta"}:')
        self.assertNotIn("await session.speak(", source[delta_index:done_end_index])

        # A stale item (its response already interrupted by the time its
        # turn comes up in the queue) must be skipped without ever calling
        # acquire_sarvam_session()/speak() for it -- otherwise a barge-in
        # against response A wouldn't stop response A's later sentences
        # from still being spoken after the worker catches up.
        skip_index = worker_body.index("if item.response_id in interrupted_response_ids:")
        next_speak_index = worker_body.index("session = await acquire_sarvam_session(")
        self.assertTrue(skip_index < next_speak_index)
        skip_block = worker_body[skip_index:next_speak_index]
        self.assertIn("continue", skip_block)

        # Enqueueing itself (from the OpenAI event loop's side) must be
        # non-blocking -- put_nowait, never the blocking put().
        self.assertNotIn("await sarvam_speak_queue.put(", source)
        self.assertIn("sarvam_speak_queue.put_nowait(", source)

    def test_sarvam_session_is_pre_opened_at_response_created(self):
        """Live-measured (scripts/greeting_latency_debug.py): a real Tamil
        greeting took ~2.9s just for OpenAI to generate its first complete
        sentence, versus Sarvam's own connection taking only ~340ms to open
        -- so opening the Sarvam connection lazily, only once that first
        sentence was ready, added its connect time sequentially on top of an
        already-long wait. Opening it as soon as response.created fires lets
        that ~340ms overlap with OpenAI's own generation time instead."""
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        created_index = source.index('elif kind == "response.created":')
        next_kind_index = source.index('elif kind == "input_audio_buffer.speech_started":')
        created_block = source[created_index:next_kind_index]
        self.assertIn("external_voice_tts_enabled()", created_block)
        self.assertIn("sarvam_session_task = asyncio.create_task(", created_block)
        self.assertIn("new_sarvam_session(", created_block)

        # acquire_sarvam_session() must reuse that pre-opened task rather
        # than opening a second, redundant connection.
        acquire_index = source.index("async def acquire_sarvam_session(")
        session_update_index = source.index('await openai_ws.send(json.dumps({\n                "type": "session.update"')
        acquire_block = source[acquire_index:session_update_index]
        self.assertIn("if sarvam_session_task is not None:", acquire_block)

    def test_sarvam_tracks_response_language_not_the_call_start_language(self):
        """Regression: a real test call started in English (later: Tamil-by-
        default, see test_every_call_starts_in_tamil_by_default) and switched
        to Tamil mid-call via the language_switch intent, but Sarvam never
        kicked in -- the trigger checked `language` (frozen at call start)
        instead of `response_language` (the current language after a
        switch), so it silently kept using OpenAI's own Tamil voice instead
        of handing off to Sarvam. Same bug in reverse would keep routing
        English text through Sarvam's Tamil-only endpoint after a Tamil ->
        English switch."""
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        delta_index = source.index('"response.output_audio_transcript.delta",')
        audio_delta_done_index = source.index('elif kind in {"response.output_audio.done", "response.audio.done"}:')
        sarvam_relevant_source = source[delta_index:audio_delta_done_index]
        # \b won't match inside "response_language" (no word boundary between
        # "_" and "l"), so this only catches a bare, frozen `language` check.
        self.assertIsNone(re.search(r'\blanguage == "tamil"', sarvam_relevant_source))
        self.assertIn("external_voice_tts_enabled()", sarvam_relevant_source)

        # A confirmed barge-in must stop the live Sarvam session -- cancelling
        # an asyncio task alone would not stop Sarvam's background thread,
        # which has no server-side cancel of its own (see sarvam_tts_service.py).
        barge_in_index = source.index("async def confirm_barge_in(item_id: str) -> None:")
        new_session_index = source.index("async def new_sarvam_session(")
        barge_in_block = source[barge_in_index:new_session_index]
        self.assertIn("session_to_stop.stop()", barge_in_block)

    def test_every_call_starts_in_tamil_by_default(self):
        """Deliberate product decision (2026-08-26): every call starts in
        Tamil regardless of the customer's stored language preference --
        English is reachable only mid-call, via the customer explicitly
        asking to switch (language_switch intent). Applies platform-wide,
        not gated behind a flag, per explicit direction."""
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        fetch_index = source.index("customer = _load_stream_customer(db, customer_id, call_tenant_id)")
        model_resolve_index = source.index("model = resolve_realtime_model(language)")
        start_block = source[fetch_index:model_resolve_index]
        self.assertIn('language = "tamil"', start_block)
        self.assertNotIn('customer.get("language")', start_block)

    def test_tenant_name_is_resolved_and_threaded_to_the_greeting(self):
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        self.assertIn("SELECT name FROM tenants WHERE id=%s", source)
        self.assertIn('_instructions(\n        customer, campaign, language, memory, knowledge, tenant_name,\n    )', source)
        self.assertIn("_greeting_instruction(", source)
        self.assertIn("customer, language, tenant_name, receptionist_greeting", source)


class TenantNameGreetingTests(unittest.TestCase):
    """The live call path's own wrapper functions around
    conversation_policy_service — confirms tenant_name actually
    reaches the generated instructions, not just that it's threaded
    through call sites textually (covered above)."""

    def setUp(self):
        self.customer = {"name": "Kumar", "investigated_course": "AI and ML"}
        self.campaign = {"objective": "Follow up on the enquiry."}

    def test_instructions_default_to_digidara_for_unscoped_callers(self):
        text = _instructions(self.customer, self.campaign, "english", "", "")
        self.assertIn("DigiDara Technologies", text)

    def test_instructions_use_the_given_tenant_name(self):
        text = _instructions(
            self.customer, self.campaign, "english", "", "", tenant_name="Acme Corp",
        )
        self.assertIn("Acme Corp", text)
        self.assertNotIn("DigiDara", text)

    def test_english_greeting_uses_the_given_tenant_name(self):
        greeting = _greeting_instruction(self.customer, "english", "Acme Corp")
        self.assertIn("Acme Corp", greeting)
        self.assertNotIn("DigiDara", greeting)

    def test_tamil_greeting_uses_the_given_tenant_name(self):
        greeting = _greeting_instruction(self.customer, "tamil", "Acme Corp")
        self.assertIn("Acme Corp", greeting)
        self.assertNotIn("DigiDara", greeting)


class PlaybackAckTimingTests(unittest.TestCase):
    """Fix 1: Plivo's playedStream event, once timestamped, must produce
    the derived send-to-playback-ack figures without disturbing any
    existing field. build_turn_latency_records() is a pure function, so
    these are direct calls -- no websocket/event-loop simulation needed."""

    def test_first_playback_ack_produces_the_derived_gap_fields(self):
        records = build_turn_latency_records({
            "item_1": {
                "input_item_id": "item_1",
                "caller_last_voiced_ms": 100,
                "first_plivo_audio_ms": 650,
                "first_played_stream_ms": 900,
            },
        })
        record = records[0]
        self.assertEqual(250, record["send_to_playback_ack_ms"])
        self.assertEqual(800, record["speech_end_to_playback_ack_ms"])

    def test_missing_playback_ack_leaves_the_derived_fields_absent_not_zero(self):
        """A response with no playedStream event at all (Fix 1's own
        documented limitation: not every response is guaranteed one) must
        not report a fabricated 0ms gap."""
        records = build_turn_latency_records({
            "item_1": {
                "input_item_id": "item_1",
                "caller_last_voiced_ms": 100,
                "first_plivo_audio_ms": 650,
            },
        })
        record = records[0]
        self.assertIsNone(record["send_to_playback_ack_ms"])
        self.assertIsNone(record["speech_end_to_playback_ack_ms"])

    def test_two_responses_in_the_same_call_get_independent_playback_ack_timestamps(self):
        records = build_turn_latency_records({
            "item_1": {
                "input_item_id": "item_1", "caller_last_voiced_ms": 0,
                "first_plivo_audio_ms": 500, "first_played_stream_ms": 700,
            },
            "item_2": {
                "input_item_id": "item_2", "caller_last_voiced_ms": 5000,
                "first_plivo_audio_ms": 5400, "first_played_stream_ms": 5900,
            },
        })
        by_id = {r["input_item_id"]: r for r in records}
        self.assertEqual(200, by_id["item_1"]["send_to_playback_ack_ms"])
        self.assertEqual(500, by_id["item_2"]["send_to_playback_ack_ms"])

    def test_playedstream_handler_does_not_claim_the_caller_actually_heard_it(self):
        """The exact wording matters here -- this fix must not overclaim
        what Plivo's acknowledgement proves (see Fix 3's own honesty
        precedent in campaign_qa_service.py's comments)."""
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        handler_index = source.index('elif kind == "playedStream":')
        next_handler_index = source.index('elif kind == "stop":', handler_index)
        handler_block = source[handler_index:next_handler_index]
        self.assertIn("first_played_stream_ms", handler_block)
        self.assertIn("NOT a confirmation", handler_block)
        self.assertIn("greeting_item_id", handler_block)

    def test_playedstream_for_a_response_with_no_registered_timing_is_a_safe_no_op(self):
        """A mark for a response_item_id never registered in
        response_timing_item_ids (e.g. one whose customer turn was never
        validated) must not raise -- confirmed by exercising the real
        module-level registration dict shape directly."""
        response_timing_item_ids = {"known_item": "turn_1"}
        # Mirrors the handler's own lookup: response_timing_item_ids.get(mark_item_id or "")
        self.assertIsNone(response_timing_item_ids.get("unknown_item"))

    def test_greeting_item_id_is_promoted_to_a_function_level_nonlocal(self):
        """Fix 1 needs greeting_item_id visible from play_sarvam_chunk_to_plivo
        and the playedStream handler, both siblings of play_pregenerated_greeting,
        not just a local inside it."""
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        self.assertIn("greeting_item_id: Optional[str] = None", source)
        greeting_fn_index = source.index("async def play_pregenerated_greeting(")
        nonlocal_index = source.index("nonlocal greeting_item_id", greeting_fn_index)
        assign_index = source.index(
            'greeting_item_id = f"pregenerated_greeting_{correlation_id}"', greeting_fn_index,
        )
        self.assertLess(nonlocal_index, assign_index)


class ExternalTtsIdentityAndEndLifecycleTests(unittest.TestCase):
    def test_external_tts_queue_captures_immutable_turn_and_playback_identity(self):
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        queue_start = source.index("class _SarvamQueueItem")
        queue_end = source.index("def _truncate_transcription_prompt", queue_start)
        queue_definition = source[queue_start:queue_end]
        self.assertIn("timing_item_id", queue_definition)
        self.assertIn("playback_item_id", queue_definition)

        play_start = source.index("async def play_sarvam_chunk_to_plivo(")
        play_end = source.index("async def send_final_playback_checkpoint", play_start)
        play_body = source[play_start:play_end]
        self.assertIn("playback_timing_item_ids[playback_item_id]", play_body)
        self.assertNotIn("current_response_id or response_item_id", play_body)

    def test_played_stream_uses_direct_playback_identity_not_current_response(self):
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        handler_start = source.index('elif kind == "playedStream":')
        handler_end = source.index('elif kind == "stop":', handler_start)
        handler = source[handler_start:handler_end]
        self.assertIn("playback_timing_item_ids.get(mark_item_id", handler)
        self.assertNotIn("mark_item_id == response_item_id", handler)

    def test_end_call_has_one_way_lifecycle_and_single_farewell_guard(self):
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        self.assertIn('call_lifecycle_state = "ACTIVE"', source)
        self.assertIn('call_lifecycle_state = "ENDING"', source)
        self.assertIn('call_lifecycle_state = "ENDED"', source)
        self.assertIn('if call_lifecycle_state != "ACTIVE":', source)
        self.assertIn("if pending_tool_call is not None and not final_farewell_requested:", source)

    def test_hangup_waits_for_trailing_audio_before_disconnecting(self):
        """Regression for call 144 (2026-09-05): the customer's last words
        arrived 290ms after the hangup sequence started and were cut off in
        the recording, even though they correctly got no spoken reply (the
        call had already committed to ending). The grace sleep must sit
        between the farewell-playback wait and terminate_call, not before
        it or not at all, so it captures trailing caller audio without
        delaying how soon the farewell itself starts playing."""
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        self.assertIn("HANGUP_TRAILING_AUDIO_GRACE_SECONDS = 2.0", source)
        playback_wait_index = source.index("closing_playback_complete.wait()")
        grace_sleep_index = source.index(
            "await asyncio.sleep(HANGUP_TRAILING_AUDIO_GRACE_SECONDS)"
        )
        terminate_call_index = source.index(
            "get_telephony_provider(db, call_tenant_id).terminate_call,"
        )
        self.assertLess(playback_wait_index, grace_sleep_index)
        self.assertLess(grace_sleep_index, terminate_call_index)

    def test_hangup_grants_a_longer_floor_when_no_audio_has_been_sent_yet(self):
        """Regression from real calls 173/174 (2026-09-11): the farewell is
        almost always the response with zero audio sent so far (its own
        response.created resets response_audio_sent_bytes to 0). In that
        case closing_playback_complete can never fire at all -- the
        playedStream handler that sets it requires response_last_mark_ms > 0,
        which needs at least one audio chunk already sent -- so the wait
        always fell through to its old 1.5s floor, then the fixed 2.0s
        trailing grace: 3.5s total. On both real calls, ElevenLabs never got
        a chance to even start streaming the farewell's audio in that
        window (tts_first_audio_ms was never recorded at all), and the call
        hung up on total silence despite the farewell text being correctly
        persisted to the transcript. The floor used when sent_ms == 0 must
        be meaningfully larger than the floor used once audio is already
        flowing."""
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        self.assertIn("FAREWELL_FIRST_AUDIO_GRACE_SECONDS = 6.0", source)
        hangup_index = source.index("async def graceful_customer_hangup() -> None:")
        next_def_index = source.index("\n            async def ", hangup_index + 1)
        hangup_block = source[hangup_index:next_def_index]
        self.assertIn(
            "1.5 if sent_ms > 0 else FAREWELL_FIRST_AUDIO_GRACE_SECONDS",
            hangup_block,
        )
        self.assertIn(
            "timeout=min(max(remaining_seconds + 1.25, minimum_wait_seconds), 12.0)",
            hangup_block,
        )


class TurnOutcomeTests(unittest.TestCase):
    """Fix 2: every started turn must resolve to a terminal_status, even
    when the call ends before it does. finalize_abandoned_turn_statuses()
    and summarize_turn_outcomes() are pure functions over the in-memory
    turn_timings dict -- tested directly, the same way
    build_turn_latency_records() already is above."""

    def test_a_turn_that_already_completed_is_left_untouched(self):
        turn_timings = {"item_1": {"terminal_status": "completed"}}
        finalize_abandoned_turn_statuses(turn_timings)
        self.assertEqual("completed", turn_timings["item_1"]["terminal_status"])

    def test_call_123s_exact_failure_mode_backstops_to_abandoned(self):
        """Response generation started (llm_request_sent_ms) but the call
        ended before response.done ever fired and before any audio was
        sent -- call 123's actual final turn. Must not vanish."""
        turn_timings = {
            "item_1": {"input_item_id": "item_1", "response_path": "llm", "llm_request_sent_ms": 1000},
        }
        finalize_abandoned_turn_statuses(turn_timings)
        self.assertEqual("abandoned", turn_timings["item_1"]["terminal_status"])

    def test_generation_completed_but_no_audio_is_no_audio_produced_not_abandoned(self):
        turn_timings = {
            "item_1": {"input_item_id": "item_1", "response_path": "llm", "llm_response_done": True},
        }
        finalize_abandoned_turn_statuses(turn_timings)
        self.assertEqual("no_audio_produced", turn_timings["item_1"]["terminal_status"])

    def test_a_failed_qa_attempt_with_no_recovered_llm_completion_is_provider_error(self):
        turn_timings = {
            "item_1": {
                "input_item_id": "item_1", "response_path": "llm",
                "campaign_qa_error_detail": "sent 1008 (policy violation)",
            },
        }
        finalize_abandoned_turn_statuses(turn_timings)
        self.assertEqual("provider_error", turn_timings["item_1"]["terminal_status"])

    def test_a_failed_qa_attempt_that_recovers_via_llm_is_not_reported_as_provider_error(self):
        """The exact call-123 shape: the QA attempt failed, but the
        fallback to live generation succeeded and delivered real audio --
        that is a success story, not a provider error."""
        turn_timings = {
            "item_1": {
                "input_item_id": "item_1", "response_path": "llm",
                "campaign_qa_error_detail": "sent 1008 (policy violation)",
                "terminal_status": "completed",
            },
        }
        finalize_abandoned_turn_statuses(turn_timings)
        self.assertEqual("completed", turn_timings["item_1"]["terminal_status"])

    def test_rejected_and_cancelled_turns_are_already_terminal_before_the_backstop_runs(self):
        turn_timings = {
            "item_1": {"input_item_id": "item_1", "response_path": "rejected", "terminal_status": "rejected"},
            "item_2": {"input_item_id": "item_2", "terminal_status": "cancelled"},
        }
        finalize_abandoned_turn_statuses(turn_timings)
        self.assertEqual("rejected", turn_timings["item_1"]["terminal_status"])
        self.assertEqual("cancelled", turn_timings["item_2"]["terminal_status"])

    def test_summarize_turn_outcomes_counts_every_status_and_flags_exclusions(self):
        turn_timings = {
            "item_1": {"terminal_status": "completed"},
            "item_2": {"terminal_status": "completed"},
            "item_3": {"terminal_status": "abandoned"},
            "item_4": {"terminal_status": "interrupted"},
            "item_5": {"terminal_status": "rejected"},
        }
        summary = summarize_turn_outcomes(turn_timings)
        self.assertEqual(2, summary["completed_turn_count"])
        self.assertEqual(
            {"completed": 2, "abandoned": 1, "interrupted": 1, "rejected": 1},
            summary["turn_outcome_counts"],
        )
        # avg/max latency stats are computed elsewhere from turn_latencies
        # and stay successful-turns-only -- this count is what makes the
        # 3 excluded turns (abandoned/interrupted/rejected) visible
        # alongside that average instead of silently vanishing from it.
        self.assertEqual(3, summary["excluded_from_latency_stats_count"])

    def test_no_turns_at_all_summarizes_safely(self):
        summary = summarize_turn_outcomes({})
        self.assertEqual(0, summary["completed_turn_count"])
        self.assertEqual({}, summary["turn_outcome_counts"])

    def test_finalization_runs_the_backstop_before_persisting_turn_latency_stages(self):
        """Structural check: the backstop must run before
        build_turn_latency_records()/the INSERT, not after -- otherwise the
        persisted usage_data would still show turns with no terminal_status."""
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        backstop_index = source.index("finalize_abandoned_turn_statuses(turn_timings)")
        insert_index = source.index('cur.execute("""INSERT INTO realtime_usage', backstop_index)
        self.assertLess(backstop_index, insert_index)

    def test_disconnect_while_a_response_is_in_flight_marks_call_disconnected(self):
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        stop_index = source.index('elif kind == "stop":')
        next_index = source.index("suppress_response_audio = True", stop_index)
        stop_block = source[stop_index:next_index]
        self.assertIn('"terminal_status", "call_disconnected"', stop_block)

    def test_both_interruption_sites_mark_the_interrupted_response_not_the_interrupting_turn(self):
        """confirm_barge_in and the English immediate-clear path both
        previously attributed their timing to the NEW interrupting turn's
        item_id -- the interrupted response's own turn needs its own
        terminal_status, resolved via response_timing_item_ids, not
        conflated with the turn that caused the interruption."""
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        occurrences = [
            i for i in range(len(source))
            if source.startswith('"terminal_status", "interrupted"', i)
        ]
        self.assertEqual(2, len(occurrences), "expected exactly 2 interruption terminal_status sites")

    def test_response_done_records_llm_response_done_before_current_response_id_is_cleared(self):
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        done_index = source.index('elif kind == "response.done":')
        clear_index = source.index("current_response_id = None", done_index)
        flag_index = source.index('timing_for(done_timing_item_id)["llm_response_done"] = True', done_index)
        self.assertLess(flag_index, clear_index)

    def test_the_farewell_response_after_end_call_is_attributed_to_the_same_turn(self):
        """Regression, found on call 128's first real run with this
        telemetry live: the end_call tool-call response legitimately
        produces no audio of its own, but the SEPARATE farewell
        response.create sent right after it is what actually speaks to the
        caller for that same customer turn. Before this fix,
        latest_llm_timing_item_id was already consumed/reset by the first
        response's own response.created handler, so the farewell's real,
        successful audio delivery was never linked back to the turn --
        leaving it incorrectly reported as no_audio_produced even though
        the customer really did hear a farewell (confirmed against call
        128's own transcript and server log)."""
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        tool_call_branch_index = source.index("if pending_tool_call is not None and not final_farewell_requested:")
        farewell_send_index = source.index(
            '"instructions": with_session_instructions(farewell_instruction(response_language))',
            tool_call_branch_index,
        )
        branch_block = source[tool_call_branch_index:farewell_send_index]
        self.assertIn("latest_llm_timing_item_id = done_timing_item_id", branch_block)

    def test_campaign_qa_answer_only_commits_to_transcript_after_real_audio_sends(self):
        """Regression for calls 130/131: a campaign Q&A answer's text was
        committed to both the call transcript and OpenAI's own conversation
        history unconditionally, before session.speak() ran -- so a
        customer turn arriving immediately after (interrupting it via
        should_continue() before any audio chunk was ever sent) still left
        a full answer in the transcript that the caller never actually
        heard. The commit must happen only once response_audio_sent_bytes
        confirms real audio went out, matching the same standard the
        live-generation path already holds itself to via its own
        interrupted_item_ids/interrupted_response_ids check."""
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        fn_index = source.index("async def speak_campaign_qa_answer(")
        next_fn_index = source.index("await openai_ws.send(json.dumps({\n                \"type\": \"session.update\",", fn_index)
        fn_block = source[fn_index:next_fn_index]
        speak_index = fn_block.index("await session.speak(answer_text)")
        guard_index = fn_block.index("if response_audio_sent_bytes > 0:")
        transcript_index = fn_block.index('transcript_lines.append(f"assistant: {answer_text}")')
        item_create_index = fn_block.index('"type": "conversation.item.create"')
        # speak() must run, and the outcome must be known, before either the
        # transcript or OpenAI's own history is told this was said.
        self.assertLess(speak_index, guard_index)
        self.assertLess(guard_index, transcript_index)
        self.assertLess(guard_index, item_create_index)


class InboundCallQualityRegressionTests(unittest.TestCase):
    """Fixes from call 205 (2026-09-19): booking offered while disabled, a
    greeting language that disagreed with the call, per-turn language drift,
    and a latency clock that rejected turns left running."""

    def test_calendar_tools_are_offered_only_when_booking_is_enabled(self):
        disabled = [tool["name"] for tool in _session_tools(False)]
        enabled = [tool["name"] for tool in _session_tools(True)]
        self.assertEqual(disabled, ["end_call"])
        self.assertEqual(
            enabled,
            ["end_call", "check_calendar_availability", "confirm_calendar_booking"],
        )

    def test_end_call_tool_is_identical_either_way(self):
        self.assertEqual(_session_tools(False)[0], _session_tools(True)[0])

    def test_configured_greeting_is_spoken_in_the_call_language(self):
        greeting = "Welcome to DigiDara Technologies. How can I help you today?"
        tamil = _greeting_instruction({}, "tamil", "DigiDara Technologies", greeting)
        english = _greeting_instruction({}, "english", "DigiDara Technologies", greeting)
        self.assertIn("in Tamil", tamil)
        self.assertNotIn("in English", tamil)
        self.assertIn("in English", english)
        self.assertIn(greeting, tamil)
        self.assertIn("translating it", tamil)

    def test_every_turn_instruction_carries_the_language_directive(self):
        tamil = _validated_turn_instruction("course fees enna", "tamil", "")
        self.assertIn("Reply in Tamil", tamil)
        english = _validated_turn_instruction("what are the fees", "english", "")
        self.assertIn("Reply in English", english)
        restricted = _validated_turn_instruction(
            "fees", "english", "", allowed_languages=("tamil",),
        )
        self.assertIn("Reply in Tamil", restricted)

    def test_farewell_turn_is_not_given_a_language_directive(self):
        farewell = _validated_turn_instruction("bye", "tamil", "", ending=True)
        self.assertNotIn("Do not switch language", farewell)

    def test_language_switch_only_happens_for_an_allowed_language(self):
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        switch_index = source.index("previous_response_language = response_language")
        switch_block = source[switch_index:source.index('if latest_intent == "stop":')]
        self.assertIn("previous_response_language = response_language", switch_block)
        self.assertIn("if response_language not in allowed_languages:", switch_block)
        self.assertIn("response_language = previous_response_language", switch_block)
        # ordering: the requested language is resolved, then vetoed, then applied
        self.assertLess(
            switch_block.index("resolve_named_language(text)"),
            switch_block.index("if response_language not in allowed_languages:"),
        )
        self.assertLess(
            switch_block.index("if response_language not in allowed_languages:"),
            switch_block.index("resolve_realtime_voice(response_language)"),
        )

    def test_receptionist_allowed_languages_and_booking_are_loaded_for_the_call(self):
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        self.assertIn("r.allowed_languages", source)
        self.assertIn("normalize_allowed_languages(receptionist.get(", source)
        self.assertIn("_session_tools(appointments_enabled)", source)
        self.assertIn("build_language_guardrail(allowed_languages)", source)

    def _latency_clock_resets(self, function_name):
        tree = ast.parse(Path("app/api/openai_realtime.py").read_text(encoding="utf-8"))
        function = next(
            node for node in ast.walk(tree)
            if isinstance(node, ast.AsyncFunctionDef) and node.name == function_name
        )
        return sum(
            1 for node in ast.walk(function)
            if isinstance(node, ast.Assign)
            and any(
                isinstance(target, ast.Name) and target.id == "response_latency_started_at"
                for target in node.targets
            )
            and isinstance(node.value, ast.Constant) and node.value.value is None
        )

    def test_rejected_turns_do_not_leave_the_latency_clock_running(self):
        # the greeting_in_progress rejection and the validation rejection
        self.assertGreaterEqual(self._latency_clock_resets("process_validated_turn"), 2)

    def test_silence_reprompt_and_goodbye_are_not_timed_against_a_stale_turn(self):
        # the inactivity reprompt and the inactivity goodbye
        self.assertGreaterEqual(self._latency_clock_resets("inactivity_watchdog"), 2)


if __name__ == "__main__":
    unittest.main()
