import os
import unittest
from pathlib import Path
from unittest.mock import patch

from app.services.conversation_policy_service import (
    build_booking_unavailable_guardrail,
    build_english_language_policy,
    build_existing_english_session_instructions,
    build_greeting_instruction,
    build_initial_session_instructions,
    build_language_guardrail,
    build_response_instruction,
    build_shared_conversation_policy,
    build_tamil_language_policy,
    build_turn_language_directive,
    classify_intent,
    count_response_sentences,
    count_response_words,
    initial_prompt_metrics,
    is_callback_intent,
    is_do_not_call_intent,
    is_dominantly_tamil_script,
    is_end_call_intent,
    is_not_interested_intent,
    is_repeat_request,
    is_short_acknowledgement,
    is_stop_intent,
    normalize_allowed_languages,
    resolve_named_language,
    should_retrieve_knowledge,
)
from app.services.tamil_conversation_service import resolve_realtime_voice
from app.utils.token_estimator import estimate_prompt_tokens


class SharedPolicyTests(unittest.TestCase):
    def setUp(self):
        self.customer = {
            "name": "Kumar",
            "language": "tamil",
            "investigated_course": "AI and ML",
        }
        self.campaign = {
            "objective": "Follow up on the enquiry.",
            "ai_prompt": "Ask the joining goal and agree a verified next step.",
        }

    def test_policy_token_budgets(self):
        self.assertLessEqual(estimate_prompt_tokens(build_shared_conversation_policy()), 500)
        self.assertLessEqual(estimate_prompt_tokens(build_tamil_language_policy()), 300)
        self.assertLessEqual(estimate_prompt_tokens(build_english_language_policy()), 220)
        self.assertLessEqual(
            initial_prompt_metrics("tamil", self.customer, self.campaign)["total_estimated_tokens"],
            1200,
        )
        self.assertLessEqual(
            initial_prompt_metrics("english", self.customer, self.campaign)["total_estimated_tokens"],
            1200,
        )

    def test_never_promises_to_personally_track_unrecordable_details(self):
        """Real call 144 (2026-09-05): the assistant told a customer "I'll
        note it and keep it confirmation-ready" about a Monday 3PM in-person
        meeting venue address -- but no table or field anywhere stores a
        venue; the only trace was free-text prose buried in the call's own
        summary, invisible to anyone who didn't open that exact call. This
        is worse than an invented fact: it's a promise the system has no
        way to keep, made directly to a real customer. The shared policy
        must forbid it and redirect to the same counsellor-callback pattern
        already used correctly for unconfirmed fees."""
        policy = build_shared_conversation_policy()
        self.assertIn("track something unrecordable", policy)
        self.assertIn("offer verification or a counsellor callback", policy)

    def test_both_initial_prompts_exclude_full_knowledge(self):
        for language in ("english", "tamil"):
            prompt = build_initial_session_instructions(
                language, self.customer, self.campaign, "Asked about timing"
            )
            self.assertNotIn("FACTUAL REFERENCE", prompt)
            self.assertIn("Prefer one short sentence", prompt)

    def test_established_english_flow_keeps_sales_playbook_and_knowledge(self):
        prompt = build_existing_english_session_instructions(
            self.customer,
            self.campaign,
            "Asked about timing",
            "Verified English fact",
        )
        self.assertIn("SALES EXECUTIVE ROLE", prompt)
        self.assertIn("COURSE ROUTE", prompt)
        self.assertIn("Verified English fact", prompt)
        self.assertIn("Asked about timing", prompt)

    def test_english_is_clear_slow_and_short_by_default(self):
        language_policy = build_english_language_policy()
        full_prompt = build_existing_english_session_instructions(
            self.customer,
            self.campaign,
            "Asked about timing",
            "Verified English fact",
        )
        for prompt in (language_policy, full_prompt):
            self.assertIn("slowly and clearly", prompt)
            self.assertIn("easy-to-understand Indian English", prompt)
            self.assertIn("8–20 spoken words", prompt)
            self.assertIn("28 words", prompt)
        self.assertIn("THIS OVERRIDES LONGER EXAMPLES", full_prompt)
        self.assertIn("Do not volunteer a pitch", full_prompt)

    def test_unclear_speech_clarifies_instead_of_ending_call(self):
        for prompt in (
            build_shared_conversation_policy(),
            build_existing_english_session_instructions(
                self.customer,
                self.campaign,
                "Asked about timing",
                "Verified English fact",
            ),
        ):
            self.assertIn("unintelligible speech", prompt)
            self.assertIn("never evidence", prompt)
            self.assertIn("keep the call open", prompt)

    def test_english_switches_only_on_explicit_customer_request(self):
        for prompt in (
            build_english_language_policy(),
            build_existing_english_session_instructions(
                self.customer,
                self.campaign,
                "Asked about timing",
                "Verified English fact",
            ),
        ):
            self.assertIn("Stay in English", prompt)
            self.assertIn("explicitly asks to speak Tamil", prompt)

    def test_response_instruction_is_query_first_and_short(self):
        english = build_response_instruction("english", "What is the fee?")
        tamil = build_response_instruction("tamil", "Fees எவ்வளவு?")
        self.assertIn("latest question", english)
        self.assertIn("second sentence only if necessary", english)
        self.assertIn("latest question", tamil)
        self.assertIn("ஒரு short sentence", tamil)

    def test_response_instruction_forbids_re_greeting_after_interruption(self):
        # Regression test for a real call (call-log 50) where the mini model
        # re-introduced itself repeatedly after being interrupted/regenerated
        # instead of following the fixed "are you still there" reprompt.
        english = build_response_instruction("english", "What is the fee?")
        self.assertIn("never reintroduce yourself", english)
        self.assertIn("interrupted", english)
        tamil = build_response_instruction("tamil", "Fees evlo")
        self.assertIn("greeting", tamil)

    def test_shared_and_established_english_prompts_forbid_re_greeting(self):
        shared = build_shared_conversation_policy()
        self.assertIn("re-greet", shared)
        established = build_existing_english_session_instructions(self.customer, self.campaign)
        self.assertIn("never reintroduce yourself", established)

    def test_response_instruction_forbids_inventing_a_topic_from_unclear_input(self):
        """Regression test for a real call (org 13, call 67) where the
        customer's turns were garbled/nonsensical (likely STT hallucination
        from noise, similar to Korean/Chinese/Urdu artifacts seen in another
        real call) and the assistant, rather than asking for clarification,
        fabricated an entirely invented scenario -- suddenly discussing
        bringing an invoice/ID proof/payment receipt to an in-person visit
        "tomorrow", none of which exists anywhere in the knowledge base or
        campaign context. This is a soft, LLM-judgment mitigation (like the
        lead-scoring rubric fix) -- its real effect can only be confirmed by
        monitoring future real calls, not asserted by this test alone."""
        english = build_response_instruction("english", "asdkjf random noise")
        self.assertIn("unclear", english)
        self.assertIn("do not guess or invent a new topic", english)
        tamil = build_response_instruction("tamil", "தானாகப் படம்பிடிக்கும்")
        self.assertIn("guess பண்ணி", tamil)

    def test_response_instruction_anchors_to_a_named_topic_switch(self):
        """Regression for two real calls (130, 131): after several turns
        about syllabus/duration, the customer asked a clearly different,
        specifically-named question ("Fees structure பற்றி சொல்லுங்க" /
        "Multi AI Agent Systems பற்றி தெரிந்துகொள்ளணும்") and the model
        answered with the previous topic's content instead, requiring the
        customer to repeat themselves. Confirmed live-generation
        (response_path=llm in both calls), not a Q&A-bank match -- this is
        a soft, LLM-judgment instruction, like the invented-topic guard
        above; its real effect can only be confirmed by monitoring future
        real calls, not asserted by this test alone."""
        english = build_response_instruction("english", "What about the fees structure?")
        self.assertIn("names a different specific aspect", english)
        self.assertIn("do not repeat or continue explaining the topic you just covered", english)
        tamil = build_response_instruction("tamil", "Fees structure பற்றி சொல்லுங்க.")
        self.assertIn("வேற specific aspect", tamil)
        self.assertIn("previous topic-ஐ திரும்ப", tamil)

    def test_greetings_disclose_ai_and_never_include_knowledge(self):
        for language in ("english", "tamil"):
            variants = {
                build_greeting_instruction(language, self.customer, seed)
                for seed in range(3)
            }
            self.assertEqual(len(variants), 3)
            for greeting in variants:
                self.assertIn("AI voice assistant", greeting)
                self.assertNotIn("FACTUAL REFERENCE", greeting)

    def test_tamil_greeting_is_free_form_not_a_recited_script(self):
        """Real user feedback (2026-08-27): the Tamil greeting sounded "read,
        not spoken" -- traced to it being the one instruction in this whole
        policy that told the model to recite one exact, pre-written sentence
        verbatim every call, unlike the English greeting (already free-form
        below) and unlike every other per-turn instruction. Fixed by giving
        the model the same creative latitude English already had, with the
        same casual-register push added to tamil_register.py."""
        greeting = build_greeting_instruction("tamil", self.customer, 0)
        self.assertNotIn("Say exactly this", greeting)
        self.assertIn("casual", greeting)
        self.assertIn(self.customer["investigated_course"], greeting)
        self.assertIn("AI voice assistant", greeting)
        self.assertIn("Do not retrieve knowledge", greeting)

    def test_tamil_greeting_forbids_romanized_script_and_locks_required_english_terms(self):
        """Regression for a real call (id 97, 2026-08-27): the free-form
        greeting fix above produced 'naan DigiDara Technologies AI voice
        assistant, unga ... enquiry ... vareṉ' -- Tamil words spelled in
        Latin letters (romanized) instead of Tamil script, which Sarvam's
        TTS would read as English rather than Tamil. A follow-up live test
        also found the model sometimes dropping the AI disclosure entirely
        or transliterating the company name into Tamil script phonetically
        ("டிஜிடாரா டெக்னோலஜி") instead of keeping it as the actual English
        name. Fixed by explicitly banning romanized Tamil and requiring the
        company name and "AI voice assistant" to appear verbatim in English."""
        greeting = build_greeting_instruction("tamil", self.customer, 0, tenant_name="Acme Corp")
        self.assertIn("never romanized/Latin-letter Tamil", greeting)
        self.assertIn('"Acme Corp"', greeting)
        self.assertIn('"AI voice assistant"', greeting)
        self.assertIn("word-for-word, never translated or transliterated", greeting)

    def test_response_metrics_count_words_and_sentences(self):
        self.assertEqual(count_response_words("Yes, evening batches are available."), 5)
        self.assertEqual(count_response_sentences("Yes. Shall I confirm the timing?"), 2)


class IntentPlannerTests(unittest.TestCase):
    def test_stop_phrases(self):
        for text in (
            "Stop", "Wait, let me speak", "Enough", "stop pannunga",
            "போதும்", "நிறுத்துங்க, நான் பேசுறேன்",
        ):
            self.assertTrue(is_stop_intent(text), text)
            self.assertEqual(classify_intent(text, "tamil"), "stop")
            self.assertFalse(should_retrieve_knowledge(text, "tamil"))

    def test_callback_phrases(self):
        for text in (
            "I am busy, call me later", "Call tomorrow",
            "இப்ப busy, later call பண்ணுங்க", "நாளைக்கு call பண்ணுங்க",
        ):
            self.assertTrue(is_callback_intent(text), text)
            self.assertEqual(classify_intent(text, "tamil"), "callback")
            self.assertFalse(should_retrieve_knowledge(text, "tamil"))
        self.assertEqual(classify_intent("busy"), "callback")

    def test_end_and_do_not_call_phrases(self):
        self.assertTrue(is_end_call_intent("Hang up", "english"))
        self.assertTrue(is_end_call_intent("Call cut பண்ணுங்க", "tamil"))
        self.assertTrue(is_end_call_intent("Not interested", "english"))
        self.assertTrue(is_do_not_call_intent("Do not call again"))
        self.assertTrue(is_do_not_call_intent("என் number remove பண்ணுங்க"))
        self.assertTrue(is_not_interested_intent("வேண்டாம்"))
        self.assertEqual(classify_intent("Not interested"), "not_interested")
        self.assertFalse(
            is_end_call_intent("Course வேண்டாம், internship சொல்லுங்க", "tamil")
        )

    def test_repeat_request_overrides_do_not_repeat_instruction(self):
        """Regression test for real teammate feedback: the customer asked
        the assistant to repeat itself, and it refused to. Root cause: the
        generic "do not repeat or resume the previous answer" instruction
        (added whenever previous_answer is set, to stop the model resuming
        an *interrupted* answer) had no awareness of the opposite,
        legitimate case -- an explicit repeat request -- and blocked it too."""
        self.assertTrue(is_repeat_request("Sorry, can you repeat that?"))
        self.assertTrue(is_repeat_request("I didn't understand, say that again"))
        self.assertTrue(is_repeat_request("மறுபடியும் சொல்லுங்க"))
        self.assertTrue(is_repeat_request("புரியல, திரும்ப சொல்லுங்க"))
        self.assertFalse(is_repeat_request("What is the course fee?"))

        english = build_response_instruction(
            "english", "Sorry, can you repeat that?",
            previous_answer="The course runs for 12 weeks.",
        )
        self.assertNotIn("Do not repeat", english)
        self.assertIn("Restate your previous answer", english)

        tamil = build_response_instruction(
            "tamil", "மறுபடியும் சொல்லுங்க",
            previous_answer="Course 12 வாரம் இருக்கும்.",
        )
        self.assertIn("திரும்ப சொல்லு", tamil)

    def test_repeat_request_without_a_previous_answer_asks_what_to_explain(self):
        english = build_response_instruction("english", "Can you repeat that?")
        self.assertIn("Ask clearly what they'd like explained", english)

    def test_response_instruction_anchors_every_turn_to_the_known_enquiry(self):
        """Regression: call 104 established 'AI System Engineer' as the topic
        in the greeting, then two turns later the model asked 'which
        program/platform are you applying to' as if it had never heard of
        it -- the per-turn instruction (unlike the greeting and the ASR
        prompt) never told the model what the customer's enquiry actually
        was, so it had to recover that purely from its own attention over
        raw conversation history, and didn't reliably do so. Every regular
        Q&A turn now restates the enquiry subject explicitly."""
        customer = {"investigated_course": "AI Systems Engineer"}
        tamil = build_response_instruction(
            "tamil", "Application process பத்தி சொல்லுங்க",
            customer=customer,
        )
        self.assertIn("AI Systems Engineer", tamil)
        self.assertIn("மறந்தது மாதிரி நடந்துக்காதே", tamil)

        english = build_response_instruction(
            "english", "Tell me about the application process",
            customer=customer,
        )
        self.assertIn("AI Systems Engineer", english)
        self.assertIn("forgotten", english)

    def test_response_instruction_allows_a_different_named_course_despite_the_anchor(self):
        """Regression: real call 153. The customer's enquiry was Digital
        Marketing, but they explicitly asked about the Generative AI and
        Agentic AI course three times. The first answer was correct and
        grounded in real knowledge (course_genai_agentic); the next two
        falsely claimed "I don't have that course's details" and pivoted
        back to Digital Marketing -- the enquiry-anchor instruction above
        ("answer within this same topic") has no carve-out for a customer
        who explicitly names a different, real DigiDARA course, so it kept
        winning over the model's own correct earlier answer. The anchor
        itself must stay intact (that's call 104's fix, above) -- this only
        adds the missing exception."""
        customer = {"investigated_course": "Digital Marketing internship"}
        tamil = build_response_instruction(
            "tamil", "எனக்குப் ஜெனரேடிவ் ஏஐ மற்றும் ஏஜென்டிக் ஏஐ கோர்ஸ் பற்றி தெரிஞ்சுக்கணும்.",
            customer=customer,
        )
        self.assertIn("Digital Marketing internship", tamil)
        self.assertIn("மறந்தது மாதிரி நடந்துக்காதே", tamil)  # anchor still intact
        self.assertIn("வேற DigiDARA course", tamil)
        self.assertIn("எனக்கு தெரியாது", tamil)

        english = build_response_instruction(
            "english", "I asked about the Generative AI and Agentic AI course.",
            customer=customer,
        )
        self.assertIn("Digital Marketing internship", english)
        self.assertIn("forgotten", english)  # anchor still intact
        self.assertIn("explicitly names a different DigiDARA course", english)
        self.assertIn("do not claim you lack that information", english)

    def test_response_instruction_without_customer_is_unchanged(self):
        # Backward compatible: existing callers (e.g. inactivity reprompt
        # paths, older tests) that don't pass a customer see no new text.
        instruction = build_response_instruction("english", "What is the fee?")
        self.assertNotIn("enquiry", instruction)

    def test_factual_queries_retrieve_in_both_languages(self):
        for language, text in (
            ("english", "What is the fee?"),
            ("english", "Do you have an evening batch?"),
            ("english", "Is placement guaranteed?"),
            ("tamil", "Fees எவ்வளவு?"),
            ("tamil", "Evening batch இருக்கா?"),
            ("tamil", "Placement guarantee இருக்கா?"),
        ):
            self.assertTrue(should_retrieve_knowledge(text, language), text)

    def test_language_switches_skip_retrieval(self):
        for text in ("Speak in Tamil", "Englishல பேசுங்க", "Tamil la pesu"):
            self.assertEqual(classify_intent(text, "english"), "language_switch")
            self.assertFalse(should_retrieve_knowledge(text, "english"))

    def test_language_switch_phrasing_without_an_explicit_speak_verb(self):
        """Real call 142 (2026-09-05): a customer switched to English with
        "Can we talk in English?", then twice tried to switch back to Tamil
        just by asking a question in Tamil, and finally with "தமிழ்ல
        சொல்றியா?"/"தமிழ்ல சொல்லு." -- none of these were classified as
        language_switch, so the compensating voice/speed session.update in
        openai_realtime.py never fired and the reply stayed in English text
        until the customer used an exact "speak"/"பேசு" verb. "talk" and
        "சொல்" (the "say/tell" root behind சொல்றியா/சொல்லு/சொல்லுங்க) needed
        to join the trigger-verb list."""
        for text, language in (
            ("Can we talk in English?", "tamil"),
            ("என்க் தமிழ்ல சொல்றியா?", "english"),
            ("தமிழ்ல சொல்லு.", "english"),
        ):
            self.assertEqual(classify_intent(text, language), "language_switch", text)

    def test_tamil_script_request_for_english_is_a_switch(self):
        """Previously only the ASCII word "english" was recognised as naming
        that language -- a Tamil-script request (e.g. "இங்கிலீஷ்ல பேசு",
        "ஆங்கிலத்துல பேசுங்க") fell through requested_language entirely and
        was never even classified as language_switch."""
        for text in ("இங்கிலீஷ்ல பேசு", "ஆங்கிலத்துல பேசுங்க"):
            self.assertEqual(classify_intent(text, "tamil"), "language_switch", text)
            self.assertEqual(resolve_named_language(text), "english", text)

    def test_is_dominantly_tamil_script_recognises_real_tamil_speech(self):
        """Voice AI bug tracker, "AI Responds in English to Tamil Input"
        (real call 212, 2026-09-22): a caller's plain Tamil turn, naming no
        language, must be recognised as Tamil speech so response_language
        can re-sync to it."""
        self.assertTrue(is_dominantly_tamil_script(
            "எனக்கு சென்னையி அண்ட் ஏஜென்ட்கே கோர்ஸ் பற்றி கொஞ்சம் சொல்ல முடியுமா?"
        ))
        self.assertTrue(is_dominantly_tamil_script("கட்டணம் எவ்வளவு?"))

    def test_is_dominantly_tamil_script_rejects_english_and_light_tanglish(self):
        """A short Tanglish aside, or plain English, must not be mistaken
        for a language switch back to Tamil -- only real margin counts."""
        for text in (
            "What are the course fees?",
            "AI course-ah?",
            "Okay",
            "",
            None,
        ):
            self.assertFalse(is_dominantly_tamil_script(text), text)

    def test_resolve_named_language_recognises_both_scripts(self):
        self.assertEqual(resolve_named_language("Speak in English"), "english")
        self.assertEqual(resolve_named_language("இங்கிலீஷ்ல பேசு"), "english")
        self.assertEqual(resolve_named_language("Tamil la pesu"), "tamil")
        self.assertEqual(resolve_named_language("தமிழ்ல பேசு"), "tamil")
        self.assertIsNone(resolve_named_language("What are the fees?"))

    def test_bare_sol_root_without_a_language_name_is_not_a_switch(self):
        """Guards the new "சொல்" trigger: it must only fire alongside an
        actual language name (requested_language), not on every "tell me"
        phrasing -- otherwise ordinary course questions like "syllabus
        சொல்லு" or "fees சொல்லுங்க" would be misclassified."""
        for text, language in (
            ("syllabus சொல்லு", "tamil"),
            ("fees சொல்லுங்க", "tamil"),
        ):
            self.assertNotEqual(classify_intent(text, language), "language_switch", text)

    def test_acknowledgements_do_not_retrieve(self):
        for text in ("yes", "no", "okay", "ஆமா", "இல்லை", "சரி"):
            self.assertTrue(is_short_acknowledgement(text))
            self.assertFalse(should_retrieve_knowledge(text, "tamil"))


class RuntimeIntegrationTests(unittest.TestCase):
    def test_english_custom_voice_is_supported(self):
        with patch.dict(os.environ, {
            "OPENAI_REALTIME_VOICE_ENGLISH": "shimmer",
            "OPENAI_REALTIME_VOICE_ENGLISH_CUSTOM_ID": "voice_english_123",
        }, clear=True):
            self.assertEqual(
                resolve_realtime_voice("english"),
                ({"id": "voice_english_123"}, "custom", "voice_english_123"),
            )

    def test_route_has_real_bilingual_barge_in_and_latest_turn_guard(self):
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        self.assertIn("confirm_barge_in", source)
        self.assertIn('"type": "response.cancel"', source)
        self.assertIn('"type": "conversation.item.truncate"', source)
        self.assertIn("clear_audio(stream_sid)", source)
        self.assertIn("interrupted_response_ids", source)
        self.assertIn("event_response_id not in interrupted_response_ids", source)
        self.assertIn("async with response_lock", source)
        self.assertIn("turn_id != latest_customer_turn_id", source)
        self.assertIn("pending_response_items.clear()", source)

    def test_database_metrics_reuse_existing_usage_json(self):
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        schema = Path("schema.sql").read_text(encoding="utf-8")
        for metric in (
            "cancelled_assistant_responses",
            "stop_intent_count",
            "callback_intent_count",
            "end_call_intent_count",
            "average_assistant_response_words",
            "maximum_assistant_response_words",
            "short_response_compliance_rate",
        ):
            self.assertIn(metric, source)
        self.assertIn("usage_data JSON", schema)
        self.assertIn("followup_required BOOLEAN", schema)


class TenantNameScopingTests(unittest.TestCase):
    """The opening greeting and system-prompt preambles used to hardcode
    'DigiDara Technologies' for every tenant's calls. They now take an
    tenant_name, defaulting to 'DigiDara Technologies' so any caller
    that doesn't pass one yet (or DigiDARA's own calls) keeps today's exact
    behavior, while a real customer tenant's calls introduce that
    tenant instead."""

    def setUp(self):
        self.customer = {"name": "Kumar", "investigated_course": "AI and ML"}
        self.campaign = {"objective": "Follow up on the enquiry."}

    def test_defaults_preserve_digidara_technologies_for_unscoped_callers(self):
        self.assertIn("DigiDara Technologies", build_shared_conversation_policy())
        self.assertIn(
            "DigiDara Technologies",
            build_existing_english_session_instructions(self.customer, self.campaign),
        )
        self.assertIn(
            "DigiDara Technologies",
            build_greeting_instruction("english", self.customer),
        )
        self.assertIn(
            "DigiDara Technologies",
            build_greeting_instruction("tamil", self.customer),
        )

    def test_customer_tenant_name_replaces_digidara_everywhere(self):
        shared = build_shared_conversation_policy("Acme Corp")
        system_prompt = build_existing_english_session_instructions(
            self.customer, self.campaign, tenant_name="Acme Corp",
        )
        greeting_en = build_greeting_instruction("english", self.customer, tenant_name="Acme Corp")
        greeting_ta = build_greeting_instruction("tamil", self.customer, tenant_name="Acme Corp")

        for text in (shared, system_prompt, greeting_en, greeting_ta):
            self.assertIn("Acme Corp", text)
            self.assertNotIn("DigiDara", text)

    def test_initial_session_instructions_thread_tenant_name_through(self):
        prompt = build_initial_session_instructions(
            "tamil", self.customer, self.campaign, tenant_name="Acme Corp",
        )
        self.assertIn("Acme Corp", prompt)
        self.assertNotIn("DigiDara", prompt)

    def test_initial_prompt_metrics_accepts_tenant_name(self):
        # Must not raise, and token counts should stay within the same
        # budget regardless of which tenant's name is substituted.
        metrics = initial_prompt_metrics(
            "tamil", self.customer, self.campaign, tenant_name="Acme Corp",
        )
        self.assertLessEqual(metrics["total_estimated_tokens"], 1200)

    def test_greeting_grammar_avoids_the_possessive_apostrophe_edge_case(self):
        # "DigiDara Technologies'" relies on the name already ending in "s"
        # for a grammatical possessive; a name that doesn't end in "s" (like
        # "Acme Corp") must not read as "Acme Corp'" with a bare apostrophe.
        greeting = build_greeting_instruction("english", self.customer, tenant_name="Acme Corp")
        self.assertNotIn("Acme Corp’", greeting)
        self.assertNotIn("Acme Corp'", greeting)


class CallLanguageAndBookingGuardrailTests(unittest.TestCase):
    """Regression: real call 205 (2026-09-19) -- a Tamil caller was answered in
    English, then Hindi for six turns, and offered appointment booking on a
    receptionist that had booking switched off."""

    def test_allowed_languages_parse_from_json_list_or_none(self):
        self.assertEqual(normalize_allowed_languages('["english", "tamil"]'), ("english", "tamil"))
        self.assertEqual(normalize_allowed_languages(["Tamil"]), ("tamil",))
        self.assertEqual(normalize_allowed_languages(b'["tamil","english"]'), ("tamil", "english"))
        self.assertEqual(normalize_allowed_languages(["tamil", "TAMIL", "tamil"]), ("tamil",))

    def test_bad_or_unsupported_config_never_mutes_the_line(self):
        both = ("english", "tamil")
        for raw in (None, "", "not json", "{}", "[]", '["hindi", "telugu"]', 5):
            self.assertEqual(normalize_allowed_languages(raw), both, raw)
        self.assertEqual(normalize_allowed_languages('["hindi", "tamil"]'), ("tamil",))

    def test_language_guardrail_names_only_the_allowed_languages(self):
        both = build_language_guardrail(("english", "tamil"))
        self.assertIn("only English and Tamil", both)
        self.assertIn("garbled", both)
        self.assertNotIn("Hindi", both)  # never invites the model to consider it
        only_tamil = build_language_guardrail(("tamil",))
        self.assertIn("only Tamil", only_tamil)
        self.assertNotIn("English and Tamil", only_tamil)

    def test_guardrails_stay_small_next_to_the_prompt_budgets(self):
        self.assertLessEqual(estimate_prompt_tokens(build_language_guardrail()), 100)
        self.assertLessEqual(estimate_prompt_tokens(build_booking_unavailable_guardrail()), 100)
        self.assertLessEqual(
            estimate_prompt_tokens(build_turn_language_directive("tamil")), 60,
        )

    def test_turn_directive_pins_the_current_language_every_turn(self):
        tamil = build_turn_language_directive("tamil")
        self.assertIn("Reply in Tamil", tamil)
        self.assertIn("garbled transcript is not such a request", tamil)
        self.assertIn("clearly asks for English or Tamil", tamil)
        self.assertIn("Reply in English", build_turn_language_directive("english"))

    def test_turn_directive_cannot_pin_a_language_the_line_disallows(self):
        self.assertIn("Reply in Tamil", build_turn_language_directive("english", ("tamil",)))
        self.assertIn("Reply in Tamil", build_turn_language_directive("klingon"))

    def test_booking_guardrail_stops_the_assistant_collecting_a_slot(self):
        text = build_booking_unavailable_guardrail()
        self.assertIn("not available", text)
        self.assertIn("Do not ask for a date, time or duration", text)
        self.assertIn("callback", text)


if __name__ == "__main__":
    unittest.main()
