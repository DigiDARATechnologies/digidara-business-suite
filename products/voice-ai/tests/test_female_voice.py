"""The caller only ever hears a female voice (24 Nov 2026: a call was
reported switching from a female to a male voice)."""

import os
import unittest
from unittest.mock import patch

from app.api import gemini_live as gl
from app.services import gemini_service, gemini_voices


class FemaleVoiceTests(unittest.TestCase):
    def test_every_known_gemini_voice_is_classified_once(self):
        self.assertFalse(gemini_voices.FEMALE_GEMINI_VOICES & gemini_voices.MALE_GEMINI_VOICES)
        self.assertEqual(gemini_voices.FEMALE_GEMINI_VOICES | gemini_voices.MALE_GEMINI_VOICES,
                         gemini_service.VALID_GEMINI_VOICES)

    def test_female_voices_are_kept(self):
        for name in ("Kore", "Aoede", "Leda", "Sulafat", "  zephyr  ", "Despina # comment"):
            self.assertIn(gemini_voices.female_voice(name), gemini_voices.FEMALE_GEMINI_VOICES)
        self.assertEqual(gemini_voices.female_voice(" aoede "), "Aoede")

    def test_male_unknown_or_empty_becomes_kore(self):
        for name in ("Puck", "Charon", "Fenrir", "Orus", "orus", "NotAVoice", "", None):
            self.assertEqual(gemini_voices.female_voice(name), "Kore")


class LiveCallVoiceTests(unittest.TestCase):
    def test_live_call_never_uses_a_male_voice(self):
        for configured, expected in (("Puck", "Kore"), ("Charon", "Kore"), ("Aoede", "Aoede"), ("", "Kore")):
            with patch.dict(os.environ, {"GEMINI_LIVE_VOICE": configured}):
                self.assertEqual(gl.gemini_live_voice(), expected)

    def test_setup_always_sends_a_female_voice(self):
        for given in ("Kore", "Fenrir", ""):
            setup = gl.build_setup_message("R", model="models/m", voice=given)["setup"]
            name = setup["generationConfig"]["speechConfig"]["voiceConfig"]["prebuiltVoiceConfig"]["voiceName"]
            self.assertIn(name, gemini_voices.FEMALE_GEMINI_VOICES)

    def test_instructions_keep_one_female_voice(self):
        rules = gl.GEMINI_SPEAKING_RULES
        self.assertIn("You are a woman", rules)
        self.assertIn("Never switch to a male voice", rules)


class TtsVoiceTests(unittest.TestCase):
    def test_tts_never_uses_a_male_voice(self):
        self.assertEqual(gemini_service._gemini_voice("Puck"), "Kore")
        self.assertEqual(gemini_service._gemini_voice("Leda"), "Leda")
        with patch.dict(os.environ, {"TAMIL_TTS_SPEAKER": "Charon"}):
            self.assertEqual(gemini_service._gemini_voice(None), "Kore")

    def test_greeting_preview_uses_the_call_voice(self):
        import inspect
        from app.services import greeting_preview_service
        src = inspect.getsource(greeting_preview_service._render_gemini)
        self.assertIn("gemini_live_voice()", src)


class BackupPathVoiceTests(unittest.TestCase):
    """Voices outside Gemini Live: OpenAI backup path, Google TTS, ElevenLabs
    language menu and Plivo's own spoken messages."""

    def test_openai_backup_path_never_uses_a_male_voice(self):
        from app.services.tamil_conversation_service import resolve_realtime_voice
        for configured, expected in (("cedar", "marin"), ("ash", "marin"), ("echo", "marin"),
                                     ("verse", "marin"), ("ballad", "marin"), ("alloy", "marin"),
                                     ("shimmer", "shimmer"), ("marin", "marin"), ("coral", "coral")):
            env = {"OPENAI_REALTIME_VOICE_TAMIL": configured, "OPENAI_REALTIME_VOICE_ENGLISH": configured,
                   "OPENAI_REALTIME_VOICE_TAMIL_CUSTOM_ID": "", "OPENAI_REALTIME_VOICE_ENGLISH_CUSTOM_ID": ""}
            with patch.dict(os.environ, env):
                for language in ("tamil", "english"):
                    self.assertEqual(resolve_realtime_voice(language)[0], expected, configured)

    def test_google_tts_never_uses_a_male_chirp_voice(self):
        from app.services import google_tts_service as google
        self.assertEqual(google.female_google_voice("ta-IN-Chirp3-HD-Puck"), "ta-IN-Chirp3-HD-Kore")
        self.assertEqual(google.female_google_voice("en-IN-Chirp3-HD-Charon"), "en-IN-Chirp3-HD-Kore")
        self.assertEqual(google.female_google_voice("ta-IN-Chirp3-HD-Aoede"), "ta-IN-Chirp3-HD-Aoede")
        with patch.dict(os.environ, {"GOOGLE_TTS_TAMIL_VOICE": "ta-IN-Chirp3-HD-Fenrir"}):
            self.assertEqual(google.resolve_google_voice("tamil"), "ta-IN-Chirp3-HD-Kore")

    def test_elevenlabs_voice_must_be_labelled_female(self):
        from app.services import elevenlabs_voices as ev
        rachel = ev.FEMALE_FALLBACK_VOICE_ID
        for label, expected in (("male", rachel), ("", rachel), ("neutral", rachel), ("female", "voice-x")):
            with patch.object(ev, "_voice_gender", return_value=label):
                self.assertEqual(ev.female_voice_id("voice-x", "key"), expected, label)
        with patch.object(ev, "_voice_gender", side_effect=RuntimeError("offline")):
            self.assertEqual(ev.female_voice_id("voice-x", "key"), rachel)
        self.assertEqual(ev.female_voice_id("", "key"), "")

    def test_menu_clip_is_rendered_with_the_female_voice(self):
        from unittest.mock import MagicMock
        from app.services import elevenlabs_service as el, elevenlabs_voices as ev
        client = MagicMock()
        client.post.return_value = MagicMock(status_code=200, content=bytes(20))
        with patch.object(el, "_is_configured", return_value=True), \
             patch.object(el, "_voice_id_for", return_value="male-voice"), \
             patch.object(ev, "_voice_gender", return_value="male"), \
             patch.object(el, "_get_sync_client", return_value=client):
            el.text_to_speech_elevenlabs_wav("x", language="tamil")
        self.assertIn(ev.FEMALE_FALLBACK_VOICE_ID, client.post.call_args[0][0])

    def test_menu_clip_is_re_recorded_once_with_the_checked_voice(self):
        from app.api import plivo
        self.assertEqual(plivo._LANGUAGE_PROMPT_PATH.name, "language_prompt_v4.wav")

    def test_live_elevenlabs_replies_use_the_checked_female_voice(self):
        import asyncio
        from app.services import elevenlabs_tts_service as tts, elevenlabs_voices as ev
        seen = {}

        async def fake_connect(url, **_):
            seen["url"] = url
            raise RuntimeError("stop here")

        session = tts.ElevenLabsSpeechSession(lambda chunk: None, lambda: True, language="tamil")
        with patch.dict(os.environ, {"ELEVENLABS_API_KEY": "k", "ELEVENLABS_TAMIL_VOICE_ID": "male-voice"}), \
             patch.object(ev, "_voice_gender", return_value="male"), \
             patch.object(tts.websockets, "connect", side_effect=fake_connect):
            with self.assertRaises(Exception):
                asyncio.run(session.start())
        self.assertIn(f"/{ev.FEMALE_FALLBACK_VOICE_ID}/stream-input", seen["url"])
        self.assertNotIn("male-voice", seen["url"])

    def test_sarvam_uses_only_female_speakers(self):
        from app.services.sarvam_tts_service import resolve_sarvam_speaker
        for configured, expected in (("shreya", "shreya"), ("Anushka", "anushka"), ("abhilash", "shreya"),
                                     ("karun", "shreya"), ("ratan", "shreya"), ("rohan", "shreya"),
                                     ("tanya", "tanya"), ("", "shreya"), ("unknown", "shreya")):
            with patch.dict(os.environ, {"SARVAM_TAMIL_SPEAKER": configured}):
                self.assertEqual(resolve_sarvam_speaker(), expected, configured)

    def test_custom_openai_voice_only_when_confirmed_female(self):
        from app.services.tamil_conversation_service import resolve_realtime_voice
        env = {"OPENAI_REALTIME_VOICE_TAMIL": "marin", "OPENAI_REALTIME_VOICE_TAMIL_CUSTOM_ID": "voice_tamil123"}
        with patch.dict(os.environ, env, clear=True):
            self.assertEqual(resolve_realtime_voice("tamil")[0], "marin")
        with patch.dict(os.environ, {**env, "OPENAI_REALTIME_CUSTOM_VOICE_IS_FEMALE": "true"}, clear=True):
            self.assertEqual(resolve_realtime_voice("tamil")[0], {"id": "voice_tamil123"})


    def test_plivo_spoken_messages_use_the_woman_voice(self):
        import inspect
        from app.api import plivo
        src = inspect.getsource(plivo)
        self.assertNotIn('"<Speak>', src)
        self.assertEqual(src.count('<Speak voice=\\"WOMAN\\">'), 2)


class VoicePitchTests(unittest.TestCase):
    """Audio converted at the wrong rate sounds deeper (male) or squeaky."""

    def test_rate_is_read_from_gemini_mime_type(self):
        self.assertEqual(gl.pcm_rate("audio/pcm;rate=24000"), 24000)
        self.assertEqual(gl.pcm_rate("audio/pcm;rate=16000"), 16000)
        self.assertEqual(gl.pcm_rate("audio/pcm"), 24000)
        self.assertEqual(gl.pcm_rate(None), 24000)
        self.assertEqual(gl.pcm_rate("audio/pcm;rate=999999"), 24000)

    def test_one_second_of_audio_stays_one_second_at_any_rate(self):
        import struct
        for rate in (24000, 16000, 22050, 44100, 48000, 8000):
            d = gl.Downsampler24kTo8k()
            total = 0
            for _ in range(10):  # ten 100 ms chunks
                total += len(d.feed(struct.pack(f"<{rate // 10}h", *([1000] * (rate // 10))), rate)) // 2
            self.assertAlmostEqual(total, 8000, delta=2, msg=rate)

    def test_live_call_uses_the_reported_rate(self):
        import inspect
        src = inspect.getsource(gl)
        self.assertIn('pcm_rate(inline.get("mimeType"))', src)


if __name__ == "__main__":
    unittest.main()
