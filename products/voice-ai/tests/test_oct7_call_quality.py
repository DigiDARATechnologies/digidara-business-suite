"""ClickUp Voice AI items, 7 Oct 2026:
- Tamil voice too fast (Harini, Rubesh)
- Chinese/Hindi words in Tamil replies (Harini)
- "three maasam" instead of "moonu maasam" (Janani)
- asked about one course, all six explained (Kiruthika)
- Call History lines don't match what was heard (Harini, Rubesh)
- other tenants' leads delivered into DigiDARA's CRM (security review)
"""

import inspect
import unittest
from unittest.mock import MagicMock, patch

from app.api import openai_realtime
from app.services import conversation_policy_service as policy
from app.services import elevenlabs_service, elevenlabs_tts_service as tts
from app.services import tenant_credentials_service as creds
from app.services.speech_text import strip_foreign_scripts, tamil_counts, to_speakable
from app.services.tamil_register import tamil_register_instruction


class VoiceSpeedTests(unittest.TestCase):
    def test_default_is_slower_than_provider_default_and_clamped(self):
        with patch.dict("os.environ", {"ELEVENLABS_SPEED": ""}):
            self.assertEqual(tts.resolve_voice_speed(), 0.9)
        with patch.dict("os.environ", {"ELEVENLABS_SPEED": "3"}):
            self.assertEqual(tts.resolve_voice_speed(), 1.2)
        with patch.dict("os.environ", {"ELEVENLABS_SPEED": "abc"}):
            self.assertEqual(tts.resolve_voice_speed(), 0.9)

    def test_both_synthesis_paths_send_speed_and_cache_by_it(self):
        self.assertIn('"speed": resolve_voice_speed()', inspect.getsource(tts))
        self.assertIn("speed", elevenlabs_service._build_payload("hi")["voice_settings"])
        with patch.dict("os.environ", {"ELEVENLABS_SPEED": "0.9"}):
            slow = elevenlabs_service._cache_key("hi", "v")
        with patch.dict("os.environ", {"ELEVENLABS_SPEED": "1.0"}):
            normal = elevenlabs_service._cache_key("hi", "v")
        self.assertNotEqual(slow, normal)


class ForeignScriptTests(unittest.TestCase):
    def test_chinese_and_hindi_are_removed_tamil_and_english_kept(self):
        self.assertEqual(strip_foreign_scripts("இந்த course 你好 மூன்று मास மாதம் ok"), "இந்த course மூன்று மாதம் ok")
        self.assertEqual(strip_foreign_scripts("plain English"), "plain English")

    def test_every_tamil_reply_gets_the_script_rule(self):
        source = inspect.getsource(openai_realtime)
        self.assertIn('TAMIL_SCRIPT_ONLY_RULE if response_language == "tamil"', source)
        self.assertIn("Never write Hindi, Chinese", openai_realtime.TAMIL_SCRIPT_ONLY_RULE)


class TamilCountTests(unittest.TestCase):
    def test_numbers_before_tamil_units_become_tamil_words(self):
        self.assertEqual(tamil_counts("course 3 மாசம் தான்"), "course மூணு மாசம் தான்")
        self.assertEqual(tamil_counts("three மாதம்"), "மூணு மாதம்")
        self.assertEqual(tamil_counts("6 மாதங்கள் internship"), "ஆறு மாதங்கள் internship")

    def test_english_units_and_phone_numbers_untouched(self):
        self.assertEqual(tamil_counts("3 months"), "3 months")
        self.assertIn("nine five zero zero", to_speakable("+91 95004 06945"))

    def test_register_rule_tells_the_model_too(self):
        self.assertIn("மூணு மாசம்", tamil_register_instruction("இந்த course எத்தனை மாசம்?"))


class SingleCourseTests(unittest.TestCase):
    def test_named_course_rule_in_turn_and_session_instructions(self):
        source = inspect.getsource(policy)
        self.assertIn("talk only about that", source)
        self.assertIn("Asked about one product or service? Discuss only it.", policy.build_english_language_policy())
        self.assertIn("மத்தவற்றை list பண்ணாதே", source)
        self.assertNotIn("மத்த courses list", source)


class InterruptedTranscriptTests(unittest.TestCase):
    def test_only_the_heard_part_is_kept(self):
        text = "Python Full Stack course three months with projects and placement support"
        heard = openai_realtime.interrupted_line_text(text, 0.3)
        self.assertTrue(heard.endswith("…"))
        self.assertTrue(text.startswith(heard[:-1]))
        self.assertLess(len(heard), len(text))

    def test_fully_played_or_unplayed(self):
        self.assertEqual(openai_realtime.interrupted_line_text("hello there", 1.0), "hello there")
        self.assertEqual(openai_realtime.interrupted_line_text("hello there", 0.0), "(interrupted before speaking)")

    def test_trim_runs_at_barge_in_not_only_before_save(self):
        source = inspect.getsource(openai_realtime)
        self.assertEqual(source.count("trim_interrupted_transcript(current_response_id or "), 3)
        self.assertIn("transcript_line_index[transcript_response_id]", source)


class Call286Tests(unittest.TestCase):
    """Outbound call 286: interrupted lines never trimmed; AI cut off by noise."""

    def setUp(self):
        self.source = inspect.getsource(openai_realtime)

    def test_trim_uses_the_reply_still_playing(self):
        self.assertEqual(self.source.count('trim_interrupted_transcript(current_response_id or playing_reply["response_id"])'), 3)
        self.assertIn('playing_reply["response_id"] = transcript_response_id', self.source)
        self.assertNotIn("if current_response_id:\n                    trim_interrupted_transcript", self.source)

    def test_tamil_barge_in_needs_real_voice(self):
        self.assertIn("300 if language == \"tamil\" else 100", self.source)
        self.assertIn("8 if language == \"tamil\" else 2", self.source)


class Call287Tests(unittest.TestCase):
    """Outbound call 287: answers opened with the duration; 'AI' heard as 'ஏய்'."""

    def test_number_first_only_when_asked(self):
        source = inspect.getsource(policy)
        self.assertNotIn("Give a verified number, fee, date, duration or timing first.", source)
        self.assertIn("If asked for a number, fee, date, duration or timing, give it first.", source)

    def test_spelled_ai_is_restored_only_before_course_words(self):
        from app.services.tamil_register import normalize_ai_mentions
        self.assertEqual(normalize_ai_mentions("எனக்கு ஏய் ஸ்கில்ஸ் கத்துக்கணும்"), "எனக்கு AI ஸ்கில்ஸ் கத்துக்கணும்")
        self.assertEqual(normalize_ai_mentions("ஏய் கோர்ஸ் பற்றி"), "AI கோர்ஸ் பற்றி")
        self.assertEqual(normalize_ai_mentions("ஏஐ எம்எல் கோர்ஸ்"), "AI எம்எல் கோர்ஸ்")
        self.assertEqual(normalize_ai_mentions("ஏய், சொல்லு"), "ஏய், சொல்லு")

    def test_tamil_turn_gets_the_ai_hint(self):
        source = inspect.getsource(openai_realtime)
        self.assertIn('text = normalize_ai_mentions((event.get("transcript") or "").strip())', source)
        self.assertIn("The caller said \\\"AI\\\" (artificial intelligence)", source)


class Tenant42CallsTests(unittest.TestCase):
    """8 Oct 2026, calls 295-298 in the boss's workspace."""

    def test_do_not_call_needs_the_callers_own_words(self):
        self.assertTrue(policy.should_block_end_call("இலையுப்பைசனா", "customer_do_not_call", "tamil"))
        self.assertTrue(policy.should_block_end_call("இல்லை", "customer_do_not_call", "tamil"))
        self.assertFalse(policy.should_block_end_call("இனிமே கால் பண்ணாதீங்க", "customer_do_not_call", "tamil"))
        self.assertFalse(policy.should_block_end_call("please don't call me again", "customer_do_not_call", "english"))
        self.assertFalse(policy.should_block_end_call("சரி bye", "customer_goodbye", "tamil"))

    def test_number_is_suppressed_only_when_the_caller_asked(self):
        source = inspect.getsource(openai_realtime)
        self.assertIn('if end_reason == "customer_do_not_call" and caller_asked_not_to_be_called:', source)

    def test_call_language_beats_campaign_default_language(self):
        self.assertIn("overrides any language instruction in the campaign script", openai_realtime.TAMIL_SCRIPT_ONLY_RULE)
        self.assertIn("Ignore any campaign line saying English is the", inspect.getsource(openai_realtime))

    def test_company_suffix_spoken_in_full(self):
        from app.services.speech_text import spoken_company_suffix
        self.assertEqual(spoken_company_suffix("DigiDARA Technologies Pvt.ltd நிறுவனத்தின்"),
                         "DigiDARA Technologies Private Limited நிறுவனத்தின்")
        self.assertEqual(spoken_company_suffix("Acme Pvt. Ltd. calling"), "Acme Private Limited calling")
        self.assertIn("Private Limited", to_speakable("DigiDARA Technologies Pvt.ltd"))


class Call299Tests(unittest.TestCase):
    """Call 299: the caller asked "எப்படி?" and the AI said goodbye and hung up."""

    def test_a_question_is_not_a_goodbye(self):
        for text in ("எப்படி?", "அங்க என்ன இருக்கிறது?", "how much is the fee", "எவ்வளவு"):
            self.assertTrue(policy.should_block_end_call(text, "customer_goodbye", "tamil"), text)

    def test_real_endings_still_end(self):
        for text in ("Okay, thank you.", "ok ok thank you mam, surely call tomorrow", "சரி, நன்றி",
                     "இல்ல, thank you", "சரி bye", "போதும்", "தேவை இல்லை"):
            self.assertFalse(policy.should_block_end_call(text, "customer_goodbye", "tamil"), text)


class Call300Tests(unittest.TestCase):
    """Call 300: Tamil-script questions missed facts that were in the knowledge base;
    an email with a stray space was read out as gibberish."""

    def test_tamil_script_loanwords_expand_to_english_search_terms(self):
        from app.livekit_agent import memory_kb
        q = memory_kb._expand_query("ஆபீஸ் அட்ரஸ் சொல்ல முடியுமா?", "ta", 42, None)
        self.assertIn("address", q)
        self.assertIn("floor", q)
        q = memory_kb._expand_query("என்னென்ன மாடுல்ஸ் கவர்ப்பண்ணுவாங்க, ஏஜென்டிக் AI கோர்ஸ்ல", "ta", 42, None)
        for word in ("modules", "syllabus", "agentic", "langgraph"):
            self.assertIn(word, q)
        self.assertIn("duration", memory_kb._expand_query("டேட்டா சயின்ஸ் டியூரேஷன்?", "ta", 42, None))

    def test_email_with_stray_space_is_spoken_as_an_email(self):
        spoken = to_speakable("support@digidaratechnologies. com-க்கு mail செய்யலாம்")
        self.assertIn("support at", spoken)
        self.assertIn("dot com", spoken)


class FirstDeclineOffersAlternativesTests(unittest.TestCase):
    """8 Oct 2026: a first "no / not interested" must offer a choice, for every tenant."""

    def setUp(self):
        self.source = inspect.getsource(openai_realtime)

    def test_instruction_is_generic_for_all_tenants(self):
        rule = openai_realtime.RETENTION_INSTRUCTION
        self.assertIn("Do NOT end the call", rule)
        self.assertIn("this business's own offerings", rule)
        self.assertNotIn("DigiDARA", rule)

    def test_first_decline_skips_the_farewell_in_both_paths(self):
        self.assertEqual(self.source.count('latest_intent == "not_interested" and offer_alternatives_first(text)'), 2)
        self.assertIn('ending=is_end_call_intent(\n                            transcript, response_language\n                        ) and not offering', self.source)
        self.assertIn('turn_instruction_text += "\\n" + RETENTION_INSTRUCTION', self.source)

    def test_only_the_first_decline_and_never_for_do_not_call(self):
        helper = self.source[self.source.index("def offer_alternatives_first"):]
        helper = helper[: helper.index("def schedule_graceful_customer_hangup")]
        self.assertIn(
            "if is_do_not_call_intent(text) or asked_wrap_up_question(recent_assistant_text):\n"
            "                    return False",
            helper,
        )
        self.assertIn('if retention["declines"] == 1:', helper)

    def test_models_first_not_interested_end_becomes_the_offer(self):
        self.assertIn('call_id and reason == "customer_not_interested"', self.source)
        self.assertIn('"reason": "offer alternatives before ending"', self.source)
        self.assertIn("only after you already offered an alternative", self.source)


class Call303Tests(unittest.TestCase):
    """Call 303: 'cannot record' the callback; asked for the number it dialled."""

    def test_guardrails_are_in_the_session(self):
        source = inspect.getsource(openai_realtime)
        self.assertIn('instructions += "\\n\\n" + CALLBACK_GUARDRAIL', source)
        self.assertIn("if not receptionist:\n        instructions += \"\\n\" + OUTBOUND_NUMBER_GUARDRAIL", source)
        self.assertIn("never say you cannot record", openai_realtime.CALLBACK_GUARDRAIL)
        self.assertIn("Never ask for their phone", openai_realtime.OUTBOUND_NUMBER_GUARDRAIL)


class SharedCrmTests(unittest.TestCase):
    ENV = {"CRM_INTEGRATION_URL": "https://crm.digidara.example/hook",
           "CRM_INTEGRATION_API_KEY": "k", "CRM_INTEGRATION_SIGNING_SECRET": "s"}

    def test_every_tenant_may_use_the_linked_digidara_crm(self):
        # 12 Oct 2026: DigiDARA CRM now files leads by the per-tenant Settings
        # link and rejects unlinked workspaces (409, event stays queued), so
        # the shared connection is no longer limited to tenant 1.
        with patch.dict("os.environ", self.ENV), patch.object(creds, "get_credential", return_value=None):
            self.assertEqual(creds.resolve_crm_credentials(MagicMock(), 20)["endpoint"], self.ENV["CRM_INTEGRATION_URL"])
            self.assertEqual(creds.resolve_crm_credentials(MagicMock(), 1)["endpoint"], self.ENV["CRM_INTEGRATION_URL"])


if __name__ == "__main__":
    unittest.main()
