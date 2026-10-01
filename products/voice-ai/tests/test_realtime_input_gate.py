import unittest

from app.services.realtime_input_gate import (
    TAMIL_TURN_GATE_PROFILE,
    TurnAudioStats,
    build_turn_stats,
    caller_perceived_latency_ms,
    is_credible_barge_in,
    assistant_echo_overlap,
    looks_like_assistant_echo,
    mulaw_rms,
    validate_turn,
)


class RealtimeInputGateTests(unittest.TestCase):
    def test_caller_perceived_latency_includes_vad_wait(self):
        self.assertEqual(caller_perceived_latency_ms(10.25, 13.75), 3500)
        self.assertEqual(caller_perceived_latency_ms(4.0, 3.0), 0)

    def test_mulaw_telephone_silence_has_zero_energy(self):
        self.assertEqual(mulaw_rms(bytes([0xFF]) * 160), 0.0)

    def test_rejects_silence_even_if_transcriber_returns_words(self):
        accepted, reason = validate_turn(
            "Thank you",
            TurnAudioStats(duration_ms=900, peak_rms=60, voiced_frames=0, total_frames=45),
        )
        self.assertFalse(accepted)
        self.assertEqual(reason, "audio_below_speech_level")

    def test_rejects_short_click_and_assistant_echo(self):
        accepted, reason = validate_turn(
            "ஆமா",
            TurnAudioStats(duration_ms=80, peak_rms=900, voiced_frames=4, total_frames=4),
        )
        self.assertFalse(accepted)
        self.assertEqual(reason, "turn_too_short")

        self.assertTrue(
            looks_like_assistant_echo(
                "இந்த course மூணு மாதம் online offline mode இருக்கு",
                "இந்த course மூணு மாதம். Online offline hybrid mode இருக்கு.",
            )
        )

    def test_accepts_real_short_tamil_reply_with_speech_energy(self):
        stats = build_turn_stats([120, 300, 520, 410, 280], 520, 220)
        accepted, reason = validate_turn("ஆமாங்க, சொல்லுங்க", stats)
        self.assertTrue(accepted)
        self.assertEqual(reason, "accepted")
        self.assertEqual(TAMIL_TURN_GATE_PROFILE, "tamil_fast_semantic_barge_in_v4")

    def test_rejects_a_fabricated_full_sentence_from_a_brief_utterance(self):
        """Regression: a real call's ~0.9s customer turn (an actual 'seri')
        was transcribed by gpt-4o-transcribe as an 11-word fabricated
        sentence about emailing support -- confirmed false by re-
        transcribing the real recording with full context, which correctly
        produced just 'seri'. Prompting the model out of this was tested
        live and made real transcriptions worse (collapsed to a random
        single sentence), so this is a deterministic, code-side check
        instead: a transcript implying far more words than the audio's own
        duration could plausibly contain gets rejected like any other
        low-credibility turn."""
        stats = TurnAudioStats(duration_ms=900, peak_rms=500, voiced_frames=10, total_frames=45)
        accepted, reason = validate_turn(
            "நன்றி! உறுப்பினர்கள் admission process பற்றி நான் "
            "support team-க்கு mail பண்ணிட்டேன்.",
            stats,
        )
        self.assertFalse(accepted)
        self.assertEqual(reason, "transcript_implausibly_long_for_audio")

    def test_rejects_a_fabrication_hidden_behind_a_pause_inflated_duration(self):
        """Regression: a real call's customer turn was just 'hello? hello?'
        with a real pause between the two words, transcribed by
        gpt-4o-transcribe as a fabricated 9-word question about course
        certification -- confirmed false by re-transcribing the real
        recording, which showed no mention of certification anywhere in the
        call. This one specifically slipped past the check above at the
        time, because stats.duration_ms (OpenAI's whole start-of-speech to
        end-of-speech window) includes the pause -- long enough that an
        implausible word count still fit under the threshold. The check
        must use actual voiced time (voiced_frames), not raw duration."""
        stats = TurnAudioStats(duration_ms=3500, peak_rms=500, voiced_frames=12, total_frames=175)
        accepted, reason = validate_turn(
            "எனக்கு மிகவும் முக்கியமானது என்னவென்றால், certification கிடைக்குமா?",
            stats,
        )
        self.assertFalse(accepted)
        self.assertEqual(reason, "transcript_implausibly_long_for_audio")

    def test_accepts_a_longer_reply_when_duration_actually_supports_it(self):
        # voiced_frames reflects ~2s of actual speech within the 3s window
        # (realistic for continuous natural speech, not mostly silence) --
        # the check is against voiced time, not the raw turn duration.
        stats = TurnAudioStats(duration_ms=3000, peak_rms=500, voiced_frames=100, total_frames=150)
        accepted, reason = validate_turn(
            "எனக்கு fees பற்றியும் duration பற்றியும் தெரிஞ்சிக்கணும்",
            stats,
        )
        self.assertTrue(accepted)
        self.assertEqual(reason, "accepted")

    def test_live_barge_in_requires_sustained_voiced_audio(self):
        self.assertFalse(is_credible_barge_in([40, 55, 70, 60, 50]))
        self.assertFalse(is_credible_barge_in(
            [50, 900, 60, 55], minimum_voiced_frames=3
        ))
        self.assertTrue(is_credible_barge_in(
            [180, 260, 340, 510, 290],
            voiced_threshold=220,
            minimum_peak_rms=260,
            minimum_voiced_frames=3,
        ))


class AssistantEchoFalsePositiveTests(unittest.TestCase):
    """Regression: real call 205 (2026-09-19). Three genuine caller answers,
    each 1.6-2.3s of clear, loud speech, were rejected as "assistant_echo"
    because their words also appeared in the assistant's last message. The
    caller was left unanswered until the 15s silence reprompt, said "Are you
    listening?", and the metric logged that wait as a 16.8s latency."""

    BOOKING_QUESTION = (
        "11:00 AM start okay, but kitni der ka slot chahiye - 30 minutes ya "
        "60 minutes? Duration bata dijiye, then I'll check availability."
    )
    LOUD_ANSWER = TurnAudioStats(
        duration_ms=1900, peak_rms=8700, average_rms=1200, voiced_frames=35, total_frames=95,
    )

    def test_a_short_answer_repeating_the_question_words_is_not_echo(self):
        self.assertFalse(looks_like_assistant_echo("30 minutes", self.BOOKING_QUESTION))
        accepted, reason = validate_turn("30 minutes", self.LOUD_ANSWER, self.BOOKING_QUESTION)
        self.assertTrue(accepted)
        self.assertEqual(reason, "accepted")

    def test_a_confirmation_reusing_the_assistants_words_in_a_new_order_is_not_echo(self):
        assistant = (
            "Great - Monday at 11:00 AM works as a starting time. How long "
            "would you like the appointment to be, 30 minutes or 60 minutes?"
        )
        caller = "yes Monday 11 AM works"
        count, words, pairs = assistant_echo_overlap(caller, assistant)
        self.assertGreaterEqual(words, 0.8)   # the old word-set rule would reject this
        self.assertLess(pairs, 0.5)           # but the words are not in the assistant's order
        self.assertFalse(looks_like_assistant_echo(caller, assistant))

    def test_a_genuine_in_order_echo_is_still_rejected(self):
        assistant = (
            "Monday to Friday 9:30 am to 7:30 pm, Saturday 10 am to 6 pm; "
            "Sunday closed."
        )
        echo = "Monday to Friday 9:30 am to 7:30 pm Saturday 10 am"
        self.assertTrue(looks_like_assistant_echo(echo, assistant))
        accepted, reason = validate_turn(echo, self.LOUD_ANSWER, assistant)
        self.assertFalse(accepted)
        self.assertEqual(reason, "assistant_echo")

    def test_two_word_turns_are_never_treated_as_echo(self):
        self.assertFalse(looks_like_assistant_echo("thank you", "okay thank you"))

    def test_overlap_reports_counts_without_returning_any_text(self):
        count, words, pairs = assistant_echo_overlap("a b c d", "a b c d e")
        self.assertEqual(count, 4)
        self.assertEqual((words, pairs), (1.0, 1.0))
        self.assertEqual(assistant_echo_overlap("", "anything"), (0, 0.0, 0.0))
        self.assertEqual(assistant_echo_overlap("hello there friend", ""), (3, 0.0, 0.0))



class Call226GateRegressionTests(unittest.TestCase):
    """Real call 226 (2026-10-01): quiet but clear caller turns were dropped."""

    def test_short_clear_english_request_is_accepted(self):
        stats = TurnAudioStats(duration_ms=2165, peak_rms=6859, average_rms=1190, voiced_frames=45)
        accepted, reason = validate_turn("Okay, can you speak in English?", stats)
        self.assertTrue(accepted, reason)

    def test_long_course_question_is_accepted(self):
        stats = TurnAudioStats(duration_ms=8142, peak_rms=7347, average_rms=1493, voiced_frames=291)
        accepted, reason = validate_turn(
            "Okay, I want to know what and all the topics will be covered as part of "
            "AI Engineer. Can you share more details about that?",
            stats,
        )
        self.assertTrue(accepted, reason)

    def test_short_weak_clip_still_rejects_fabricated_sentence(self):
        stats = TurnAudioStats(duration_ms=1000, peak_rms=500, voiced_frames=20)
        accepted, reason = validate_turn(
            "Can you please tell me whether the certification is valid abroad?", stats,
        )
        self.assertFalse(accepted)
        self.assertEqual(reason, "transcript_implausibly_long_for_audio")


if __name__ == "__main__":
    unittest.main()
