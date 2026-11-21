"""Tests for the pre-generated campaign Q&A bank.

Generation tests mock the HTTP call to OpenAI entirely -- this must never
make a real network call during a routine test run. Matching tests use a
mocked db cursor; the threshold tests mock _BM25Index.query() directly so
they aren't tied to BM25's exact scoring math (the threshold itself is
documented as a rough starting guess, not a tuned invariant), while a
separate end-to-end test exercises the real BM25 index over a small
realistic corpus.
"""

import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app.services import campaign_qa_service


def _mock_db(fetchall_return=None):
    db = MagicMock()
    cursor = MagicMock()
    db.cursor.return_value = cursor
    if fetchall_return is not None:
        cursor.fetchall.return_value = fetchall_return
    return db, cursor


class GenerateQaBankTests(unittest.TestCase):
    """The OpenAI path (VOICE_CALL_ENGINE=openai / no Gemini key)."""

    def setUp(self):
        patcher = patch("app.services.gemini_engine.gemini_text_key", return_value="")
        patcher.start()
        self.addCleanup(patcher.stop)

    @patch("app.services.campaign_qa_service.resolve_openai_api_key", return_value="")
    def test_no_api_key_returns_false_without_touching_the_db(self, _key):
        db, cursor = _mock_db()
        result = campaign_qa_service.generate_qa_bank(
            db, 1, 1, {"objective": "x", "ai_prompt": "y"},
        )
        self.assertFalse(result)
        cursor.execute.assert_not_called()

    @patch("app.services.campaign_qa_service.get_fast_context", return_value="fees vary by batch")
    @patch("app.services.campaign_qa_service._openai_chat_json")
    @patch("app.services.campaign_qa_service.resolve_openai_api_key", return_value="sk-test")
    def test_successful_generation_writes_only_well_formed_pairs(self, _key, chat_json, _ctx):
        chat_json.return_value = {
            "pairs": [
                {
                    "question_ta": "fees evlo", "question_en": "what is the fee",
                    "answer_ta": "kettu sollunga", "answer_en": "please ask us directly",
                },
                # Missing question_ta -- must be dropped, not inserted.
                {
                    "question_ta": "", "question_en": "a malformed row",
                    "answer_ta": "x", "answer_en": "y",
                },
            ],
        }
        db, cursor = _mock_db()
        result = campaign_qa_service.generate_qa_bank(
            db, 1, 5, {"objective": "obj", "ai_prompt": "prompt"},
        )
        self.assertTrue(result)

        delete_sql, delete_params = next(
            call.args for call in cursor.execute.call_args_list
            if "DELETE FROM campaign_qa_pairs" in call.args[0]
        )
        self.assertIn("DELETE FROM campaign_qa_pairs", delete_sql)
        self.assertEqual((1, 5), delete_params)

        insert_sql, rows = cursor.executemany.call_args_list[0].args
        self.assertIn("INSERT INTO campaign_qa_pairs", insert_sql)
        self.assertEqual(1, len(rows), "the malformed row must be dropped, not inserted")
        self.assertEqual((1, 5, "fees evlo", "what is the fee", "kettu sollunga", "please ask us directly"), rows[0])
        db.commit.assert_called()

    @patch("app.services.campaign_qa_service.get_fast_context", return_value="")
    @patch("app.services.campaign_qa_service._openai_chat_json")
    @patch("app.services.campaign_qa_service.resolve_openai_api_key", return_value="sk-test")
    def test_successful_generation_invalidates_its_own_cache(self, _key, chat_json, _ctx):
        """Regression: a real call caught this. generate_qa_bank() was
        called directly (bypassing campaign_service.py's create/update
        path, the only place that invalidated the cache separately), so a
        long-running server's in-memory cache stayed pinned on an earlier
        (empty) lookup and a freshly generated bank was silently never
        matched against. generate_qa_bank() must invalidate its own cache
        on success so no caller can forget to."""
        chat_json.return_value = {
            "pairs": [{
                "question_ta": "q", "question_en": "q",
                "answer_ta": "a", "answer_en": "a",
            }],
        }
        db, _cursor = _mock_db(fetchall_return=[])
        # Simulate a prior lookup having cached "no pairs" for this campaign.
        campaign_qa_service.match_qa(db, 3, 8, "anything", "english")
        self.assertIn((3, 8), campaign_qa_service._PAIRS_CACHE)

        campaign_qa_service.generate_qa_bank(db, 3, 8, {"objective": "o", "ai_prompt": "p"})

        self.assertNotIn((3, 8), campaign_qa_service._PAIRS_CACHE)
        self.assertNotIn((3, 8), campaign_qa_service._INDEX_CACHE)

    @patch("app.services.campaign_qa_service.get_fast_context", return_value="")
    @patch("app.services.campaign_qa_service._openai_chat_json", side_effect=RuntimeError("boom"))
    @patch("app.services.campaign_qa_service.resolve_openai_api_key", return_value="sk-test")
    def test_api_failure_is_caught_and_never_touches_the_db(self, _key, _chat, _ctx):
        db, cursor = _mock_db()
        result = campaign_qa_service.generate_qa_bank(db, 1, 5, {"objective": "o", "ai_prompt": "p"})
        self.assertFalse(result)
        cursor.execute.assert_not_called()

    @patch("app.services.campaign_qa_service.get_fast_context", return_value="")
    @patch("app.services.campaign_qa_service._openai_chat_json", return_value={"pairs": []})
    @patch("app.services.campaign_qa_service.resolve_openai_api_key", return_value="sk-test")
    def test_empty_pairs_returns_false(self, _key, _chat, _ctx):
        db, cursor = _mock_db()
        result = campaign_qa_service.generate_qa_bank(db, 1, 5, {})
        self.assertFalse(result)


class MatchQaThresholdTests(unittest.TestCase):
    """Threshold behavior, decoupled from BM25's exact scoring math via a
    mocked index -- match_qa must respect MATCH_MIN_SCORE regardless of how
    the underlying scores are actually computed."""

    def setUp(self):
        campaign_qa_service.invalidate_qa_index(9, 9)

    def test_no_bank_at_all_returns_none(self):
        db, _cursor = _mock_db(fetchall_return=[])
        self.assertIsNone(campaign_qa_service.match_qa(db, 9, 9, "what is the fee", "english"))

    def test_call_122_tamil_email_request_bypasses_campaign_qa(self):
        """A real email-ID request incorrectly received the syllabus answer
        twice because generic Tamil words pushed its BM25 score above 1.8.
        Contact requests must take the safe live-generation fallback before
        the index is even consulted."""
        db, cursor = _mock_db(fetchall_return=[{
            "question_ta": "syllabus-la enna irukku",
            "question_en": "what topics are covered in the syllabus",
            "answer_ta": "syllabus answer",
            "answer_en": "syllabus answer",
        }])
        self.assertIsNone(campaign_qa_service.match_qa(
            db, 9, 9, "என்ன மெயில் ஐடிக்கு நம்ம மெயில் பண்ணறது", "tamil",
        ))
        cursor.execute.assert_not_called()

    def test_tanglish_and_english_email_requests_bypass_campaign_qa(self):
        for transcript in (
            "entha mail id ku mail anupurathu",
            "what email address should I send this to",
        ):
            with self.subTest(transcript=transcript):
                db, cursor = _mock_db(fetchall_return=[{
                    "question_ta": "syllabus-la enna irukku",
                    "question_en": "what topics are covered in the syllabus",
                    "answer_ta": "syllabus answer",
                    "answer_en": "syllabus answer",
                }])
                self.assertIsNone(campaign_qa_service.match_qa(
                    db, 9, 9, transcript, "tamil",
                ))
                cursor.execute.assert_not_called()

    def test_score_above_threshold_returns_the_requested_language_answer(self):
        db, _cursor = _mock_db(fetchall_return=[
            {"question_ta": "ta q", "question_en": "en q", "answer_ta": "TA", "answer_en": "EN"},
        ])
        # text carries enough real (non-mocked) meaningful-overlap with the
        # query for the new overlap gate to pass -- this test is about the
        # threshold/language-field lookup, not about overlap scoring itself.
        fake_doc = SimpleNamespace(id="0", text="course fee amount")
        with patch.object(
            campaign_qa_service._BM25Index, "query",
            return_value=[(campaign_qa_service.MATCH_MIN_SCORE + 1, fake_doc)],
        ):
            self.assertEqual("EN", campaign_qa_service.match_qa(db, 9, 9, "course fee amount", "english"))
            self.assertEqual("TA", campaign_qa_service.match_qa(db, 9, 9, "course fee amount", "tamil"))

    def test_score_below_threshold_falls_back_to_none(self):
        db, _cursor = _mock_db(fetchall_return=[
            {"question_ta": "ta q", "question_en": "en q", "answer_ta": "TA", "answer_en": "EN"},
        ])
        fake_doc = SimpleNamespace(id="0")
        with patch.object(
            campaign_qa_service._BM25Index, "query",
            return_value=[(campaign_qa_service.MATCH_MIN_SCORE - 0.01, fake_doc)],
        ):
            self.assertIsNone(campaign_qa_service.match_qa(db, 9, 9, "unrelated", "english"))

    def test_no_results_at_all_returns_none(self):
        db, _cursor = _mock_db(fetchall_return=[
            {"question_ta": "ta q", "question_en": "en q", "answer_ta": "TA", "answer_en": "EN"},
        ])
        with patch.object(campaign_qa_service._BM25Index, "query", return_value=[]):
            self.assertIsNone(campaign_qa_service.match_qa(db, 9, 9, "anything", "english"))

    def test_invalidate_forces_a_fresh_load_from_the_db(self):
        db, cursor = _mock_db(fetchall_return=[
            {"question_ta": "a", "question_en": "en q", "answer_ta": "ta1", "answer_en": "en1"},
        ])
        fake_doc = SimpleNamespace(id="0", text="course fee amount")
        with patch.object(campaign_qa_service._BM25Index, "query", return_value=[(99, fake_doc)]):
            self.assertEqual("en1", campaign_qa_service.match_qa(db, 9, 9, "course fee amount", "english"))

            campaign_qa_service.invalidate_qa_index(9, 9)
            cursor.fetchall.return_value = [
                {"question_ta": "a", "question_en": "en q", "answer_ta": "ta2", "answer_en": "en2"},
            ]
            self.assertEqual("en2", campaign_qa_service.match_qa(db, 9, 9, "course fee amount", "english"))


class MatchQaRealBm25Tests(unittest.TestCase):
    """End-to-end over the real BM25 index (no mocking of the scoring
    itself), to confirm the actual plumbing -- not just the threshold
    check -- picks the right pair out of a small realistic bank."""

    def setUp(self):
        campaign_qa_service.invalidate_qa_index(7, 7)

    def test_the_closest_real_question_wins_over_an_unrelated_customer_turn(self):
        """A 5-pair bank, not 2 -- BM25's IDF shifts with corpus size (a real
        12-pair campaign bank scored its genuine fee match at 5.373; this
        same query against only a 2-pair corpus scored just 1.751, which
        MATCH_MIN_SCORE=1.8 correctly rejects as too small a real-world
        bank to trust -- confirmed directly, not guessed, when raising the
        threshold after a real call exposed 1.0 as too permissive). Sized
        closer to a real bank so this test's score reflects real behavior."""
        db, _cursor = _mock_db(fetchall_return=[
            {
                "question_ta": "இந்த கோர்ஸ் fees எவ்வளவு ஆகும்",
                "question_en": "what is the course fee amount",
                "answer_ta": "கட்டணம் batch படி மாறும், எங்க team-ஐ தொடர்பு கொள்ளுங்க",
                "answer_en": "the fee depends on the batch, please contact our team directly",
            },
            {
                "question_ta": "இந்த கோர்ஸ் எத்தனை மாசம் இருக்கும்",
                "question_en": "how many months is the course",
                "answer_ta": "மூணு மாசம் course இது",
                "answer_en": "this course runs for three months",
            },
            {
                "question_ta": "இது online-ா offline-ா",
                "question_en": "is this course online or offline",
                "answer_ta": "online, offline மற்றும் hybrid modes இருக்கு",
                "answer_en": "we offer online, offline, and hybrid modes",
            },
            {
                "question_ta": "syllabus-ல என்ன இருக்கு",
                "question_en": "what topics are covered in the syllabus",
                "answer_ta": "AI foundations, LLMs, RAG இருக்கும்",
                "answer_en": "you'll learn AI foundations, LLMs, and RAG",
            },
            {
                "question_ta": "course முடிச்சதுக்கு அப்புறம் job guarantee இருக்கா",
                "question_en": "is there a job guarantee after completing the course",
                "answer_ta": "job guarantee இல்ல, ஆனா career support தருவோம்",
                "answer_en": "no job guarantee, but we provide career support",
            },
        ])
        result = campaign_qa_service.match_qa(
            db, 7, 7, "can you tell me the course fee amount please", "english",
        )
        self.assertEqual(
            "the fee depends on the batch, please contact our team directly", result,
        )

    def test_a_genuinely_unrelated_turn_does_not_match(self):
        db, _cursor = _mock_db(fetchall_return=[
            {
                "question_ta": "இந்த கோர்ஸ் fees எவ்வளவு ஆகும்",
                "question_en": "what is the course fee amount",
                "answer_ta": "கட்டணம் batch படி மாறும்",
                "answer_en": "the fee depends on the batch",
            },
        ])
        result = campaign_qa_service.match_qa(db, 7, 7, "seri nandri", "tamil")
        self.assertIsNone(result)

    def test_a_weakly_related_question_no_longer_gets_the_wrong_canned_answer(self):
        """Regression for a real call (117): the customer asked who answers
        if they call the enrollment number -- 'இந்த நம்பரை கால் பண்ணா யார்
        எனக்கு ரெஸ்பான்ஸ் பண்ணுவா' -- and the bank confidently answered with
        the FEES pair instead (score 1.377), which was then repeated
        verbatim even after the customer explicitly said it was wrong. This
        is exactly the class of false positive MATCH_MIN_SCORE=1.8 (raised
        from 1.0) exists to reject -- confirmed by measuring this real
        question against this campaign's real bank content directly, not
        guessed."""
        db, _cursor = _mock_db(fetchall_return=[
            {
                "question_ta": "இந்த கோர்ஸுக்கு fees எவ்வளவு ஆகும்",
                "question_en": "how much is the fee for this course",
                "answer_ta": "பீஸ் batch மற்றும் ஆஃபர்ஸை பொறுத்து மாறும், எக்ஸாக்ட் அமௌன்ட் counsellor தான் கன்ஃபர்ம் பண்ணுவாங்க",
                "answer_en": "fees vary by batch and offers; the counsellor will confirm the exact amount",
            },
            {
                "question_ta": "இந்த கோர்ஸ் online-ா offline-ா",
                "question_en": "is this course online or offline",
                "answer_ta": "online, offline மற்றும் hybrid modes இருக்கு",
                "answer_en": "we offer online, offline, and hybrid modes",
            },
            {
                "question_ta": "என்ரோல்மென்ட் ப்ராசஸ் எப்படி",
                "question_en": "how is the enrollment process",
                "answer_ta": "வெப்சைட் ஃபார்ம் அல்லது கால் மூலம் என்ரோல் பண்ணலாம்",
                "answer_en": "you can enroll via website form, call, or WhatsApp",
            },
            {
                "question_ta": "ஃப்ரீ டெமோ கிளாஸ் இருக்கா",
                "question_en": "is there a free demo class available",
                "answer_ta": "ஆமாம், டைமிங் அண்ட் பேட்ச் அவைலபிலிட்டி பொறுத்து இருக்கு",
                "answer_en": "yes, free demos are available depending on timing and batch",
            },
        ])
        result = campaign_qa_service.match_qa(
            db, 7, 7,
            "இந்த நம்பரை கால் பண்ணா யார் எனக்கு ரெஸ்பான்ஸ் பண்ணுவா", "tamil",
        )
        self.assertIsNone(
            result,
            "a weakly related question must fall through to live generation, "
            "not get the wrong canned answer",
        )

    def _real_campaign_2_shaped_bank(self):
        """The actual 12-pair Q&A bank from the real campaign (id=2) that
        produced both the call-122 email false positive and the call-123
        models/deployment false positive. Used verbatim (not trimmed) --
        BM25's IDF shifts with corpus size (already documented above), and
        a smaller hand-picked subset was measured to rank a genuine
        duration question's top match differently than the real bank
        does, which would make this test assert something the real bank
        doesn't actually do."""
        return [
            {
                "question_ta": "AI Systems Engineer course-ஐ எவ்வளவு காலம் படிக்கணும்?",
                "question_en": "How long do I need to study for the AI Systems Engineer course?",
                "answer_ta": "AI Systems Engineer program பன்னிரண்டு வாரம் நீடிக்கும், அதில் practical project-களும் இருக்காங்க.",
                "answer_en": "The AI Systems Engineer program lasts 12 weeks and includes practical projects.",
            },
            {
                "question_ta": "இந்த course online-லயா அல்லது offline-லயா இருக்கும்?",
                "question_en": "Is this course online or offline?",
                "answer_ta": "Course mode பற்றி specific info இல்ல, ஆனா DigiDARA online, Trichy offline, hybrid modes support பண்ணுது.",
                "answer_en": "We don't have exact mode details for this course, but DigiDARA offers online, offline in Trichy, and hybrid modes.",
            },
            {
                "question_ta": "Course-க்கு சேர்வதற்கு என்ன prerequisites இருக்கணும்?",
                "question_en": "What are the prerequisites to join the course?",
                "answer_ta": "Prerequisite-ஐப் பற்றி specific info இல்ல, உங்கள் background-ஐ கேட்டு counsellor சரியான advise தருவாங்க.",
                "answer_en": "We don't have specific prerequisites listed; a counsellor will guide you based on your background.",
            },
            {
                "question_ta": "Fees எவ்வளவு தான் இந்த course-க்கு?",
                "question_en": "How much is the fee for this course?",
                "answer_ta": "Fees batch மற்றும் offers-ஐப் பொறுத்து மாறும், exact amount counsellor தான் confirm பண்ணுவாங்க.",
                "answer_en": "Fees vary by batch and offers; the counsellor will confirm the exact amount.",
            },
            {
                "question_ta": "Course syllabus-ல் என்ன என்ன கற்றுக்கொடுக்குறாங்க?",
                "question_en": "What topics are covered in the course syllabus?",
                "answer_ta": (
                    "AI foundations, LLMs, prompt engineering, RAG, vector DB, "
                    "multimodal AI, AI agents, LangGraph, automation, product "
                    "deployment கற்றுக்கொடுக்குறாங்க."
                ),
                "answer_en": "You'll learn AI foundations, LLMs, prompt engineering, RAG, vector databases, multimodal AI, AI agents, LangGraph, automation, and product deployment.",
            },
            {
                "question_ta": "Course முடிச்ச பிறகு வேலை கிடைக்கும் guarantee இருக்குமா?",
                "question_en": "Is there a job guarantee after completing the course?",
                "answer_ta": "வேலை guarantee கிடையாது, ஆனா career support, portfolio guidance, mock interviews கொடுக்குறோம்.",
                "answer_en": "There's no job guarantee, but we provide career support, portfolio guidance, and mock interviews.",
            },
            {
                "question_ta": "Internship option உண்டா இந்த course-க்கு?",
                "question_en": "Is there an internship option with this course?",
                "answer_ta": "Internship details இந்த course-க்கு specific-ஆ இல்ல, ஆனா DigiDARA-ல internship-கள் 15 நாள் முதல் ஒரு மாதம் வரை இருக்கும்.",
                "answer_en": "No specific internship info for this course, but DigiDARA internships last 15 days to one month.",
            },
            {
                "question_ta": "Enrollment process எப்படி இருக்கு?",
                "question_en": "How is the enrollment process?",
                "answer_ta": "Website form, call/WhatsApp +91 95004 06945, mail support@digidaratechnologies.com அல்லது Trichy office-க்கு நேரில் போய enroll பண்ணலாம்.",
                "answer_en": "You can enroll via website form, call or WhatsApp +91 95004 06945, email support@digidaratechnologies.com, or visit the Trichy office.",
            },
            {
                "question_ta": "Free demo class கிடைக்குமா?",
                "question_en": "Is there a free demo class available?",
                "answer_ta": "ஆமாம், free demo கேட்கலாம், timing மற்றும் batch availability-ஐப் பொறுத்து arrange பண்ணுவாங்க.",
                "answer_en": "Yes, free demos are available depending on timing and batch availability.",
            },
            {
                "question_ta": "Course timing என்ன மாதிரி இருக்கும்னு சொல்ல முடியுமா?",
                "question_en": "Can you tell me about the course timings?",
                "answer_ta": "Timing batch-ஐப் பொறுத்து மாறும், counsellor-ஐ contact பண்ணி exact details தெரிஞ்சிக்கலாம்.",
                "answer_en": "Timings vary by batch; please contact a counsellor for exact details.",
            },
            {
                "question_ta": "Placement support எப்படி இருக்கும்?",
                "question_en": "How is the placement support?",
                "answer_ta": "Placement guarantee இல்லை, ஆனா resume, LinkedIn optimization, mock interview support கொடுக்குறோம்.",
                "answer_en": "No placement guarantee, but we provide resume help, LinkedIn optimization, and mock interview support.",
            },
            {
                "question_ta": "Joining date confirm பண்ணணும்னு சொன்னா எப்படி proceed பண்ணலாம்?",
                "question_en": "If I want to confirm joining date, how do I proceed?",
                "answer_ta": "Joining date மற்றும் fees counsellor confirm பண்ணுவாங்க, நீங்களோட contact details collect பண்ணி callback arrange பண்ணலாம்.",
                "answer_en": "The counsellor confirms joining date and fees; we can take your contact details and arrange a callback.",
            },
        ]

    def test_call_123_models_deployment_question_no_longer_gets_the_enrollment_answer(self):
        """Regression for call 123: a models/deployment question scored
        2.475 against the unrelated 'Enrollment process' pair -- above
        MATCH_MIN_SCORE=1.8 -- with the only shared token being the generic
        word 'process'. The meaningful-overlap gate (Call 123's own
        evidence for MINIMUM_MEANINGFUL_OVERLAP) must reject this even
        though the raw score clears the threshold."""
        db, _cursor = _mock_db(fetchall_return=self._real_campaign_2_shaped_bank())
        result = campaign_qa_service.match_qa(
            db, 8, 8,
            "எனக்கு இதுக்குள்ளிருக்கா models எல்லாம் தெரிந்துக்கணும், "
            "deployment process என்ன தெரிஞ்சுக்கணும்.",
            "tamil",
        )
        self.assertIsNone(result)

    def test_call_123_explicit_complaint_does_not_match_the_syllabus_pair_either(self):
        db, _cursor = _mock_db(fetchall_return=self._real_campaign_2_shaped_bank())
        result = campaign_qa_service.match_qa(
            db, 8, 8,
            "நான் உன்கிட்ட கேட்டது, என்னென்ன எத்திக்கே பற்றி நான் "
            "தெரிஞ்சுக்கணும், புது மாடுல்ஸ் என்ன? அப்படின்னு கேட்டேன்.",
            "tamil",
        )
        self.assertIsNone(result)

    def test_call_124_agentic_ai_questions_do_not_get_enrollment_answers(self):
        """Both real Call 124 phrasings previously scored 2.475 against
        Enrollment process despite sharing no meaningful campaign term.
        They must fall through to the normal LLM/RAG path."""
        cases = (
            "எனக்கு already experience இருக்கு, எனக்கு agentic AI பற்றி "
            "எனக்கு தெரிஞ்சிக்கணும்.",
            "நான் ஏஜெண்டிக் ஏ பற்றி தான் கேட்கிறேன். system engineers ல "
            "அந்த மாடல் இருக்கு.",
        )
        for transcript in cases:
            with self.subTest(transcript=transcript):
                db, _cursor = _mock_db(fetchall_return=self._real_campaign_2_shaped_bank())
                self.assertIsNone(
                    campaign_qa_service.match_qa(db, 8, 8, transcript, "tamil"),
                )

    def test_exact_course_mode_question_still_matches(self):
        db, _cursor = _mock_db(fetchall_return=self._real_campaign_2_shaped_bank())
        result = campaign_qa_service.match_qa(
            db, 8, 8, "இந்த course online-லயா அல்லது offline-லயா இருக்கும்?", "tamil",
        )
        self.assertIn("hybrid modes", result)

    def test_valid_fee_duration_and_placement_matches_still_pass_the_overlap_gate(self):
        """The general safety net must not cost the campaign its real,
        already-working fast paths -- three realistic rephrasings of
        genuinely valid questions, each sharing 2-3 meaningful terms with
        their correct pair (measured directly, not assumed)."""
        cases = (
            (
                # Call 327: a counsellor deferral is left to live generation,
                # which has the knowledge base (see is_deferral_answer).
                "இந்த course-க்கு fees எவ்வளவு ஆகும் சொல்லுங்க",
                None,
            ),
            (
                "எவ்வளவு நாள் படிக்கணும் இந்த course முடிக்க",
                "AI Systems Engineer program பன்னிரண்டு வாரம் நீடிக்கும், அதில் practical project-களும் இருக்காங்க.",
            ),
            (
                "படிச்ச பிறகு வேலை வாங்கி தர முடியுமா",
                "வேலை guarantee கிடையாது, ஆனா career support, portfolio guidance, mock interviews கொடுக்குறோம்.",
            ),
        )
        for query, expected_answer in cases:
            with self.subTest(query=query):
                db, _cursor = _mock_db(fetchall_return=self._real_campaign_2_shaped_bank())
                result = campaign_qa_service.match_qa(db, 8, 8, query, "tamil")
                self.assertEqual(expected_answer, result)

    def test_exact_syllabus_repeat_still_matches(self):
        db, _cursor = _mock_db(fetchall_return=self._real_campaign_2_shaped_bank())
        result = campaign_qa_service.match_qa(
            db, 8, 8, "Course syllabus-ல் என்ன என்ன கற்றுக்கொடுக்குறாங்க?", "tamil",
        )
        self.assertIn("AI foundations", result)


class MeaningfulOverlapTests(unittest.TestCase):
    """Direct unit coverage for the overlap helper itself, independent of
    BM25 scoring -- English, Tamil script, and Tanglish."""

    def test_shared_stopwords_alone_do_not_count(self):
        self.assertEqual(
            0,
            campaign_qa_service._meaningful_term_overlap_count(
                "என்ன இருக்கு", "என்ன ஆகும்",
            ),
        )

    def test_shared_content_words_count(self):
        self.assertEqual(
            3,
            campaign_qa_service._meaningful_term_overlap_count(
                "can you tell me the course fee amount please",
                "what is the course fee amount",
            ),
        )

    def test_single_generic_shared_word_is_not_enough_on_its_own(self):
        """The exact call-123 case: 'process' is a real, non-stopword word,
        but sharing only that one word should not clear
        MINIMUM_MEANINGFUL_OVERLAP=2 on its own."""
        count = campaign_qa_service._meaningful_term_overlap_count(
            "deployment process என்ன தெரிஞ்சுக்கணும்", "Enrollment process எப்படி இருக்கு?",
        )
        self.assertEqual(1, count)
        self.assertLess(count, campaign_qa_service.MINIMUM_MEANINGFUL_OVERLAP)


class GenerateQaBankGeminiTests(unittest.TestCase):
    @patch("app.services.campaign_qa_service.get_fast_context", return_value="fees vary by batch")
    @patch("app.services.campaign_qa_service._openai_chat_json")
    @patch("app.services.gemini_engine.chat_text")
    @patch("app.services.gemini_engine.gemini_text_key", return_value="AIzaKEY")
    def test_uses_gemini_and_never_openai(self, _key, chat_text, openai_json, _ctx):
        chat_text.return_value = (
            '{"pairs": [{"question_ta": "q", "question_en": "q", "answer_ta": "a", "answer_en": "a"}]}'
        )
        db, cursor = _mock_db()
        with patch("app.services.shared_usage_service.record_shared_service_usage") as usage:
            self.assertTrue(campaign_qa_service.generate_qa_bank(db, 1, 5, {"objective": "o", "ai_prompt": "p"}))
        openai_json.assert_not_called()
        self.assertEqual(chat_text.call_args.args[0], "AIzaKEY")
        self.assertEqual(chat_text.call_args.kwargs["response_format"], {"type": "json_object"})
        self.assertEqual(usage.call_args.kwargs["provider"], "google")



if __name__ == "__main__":
    unittest.main()
