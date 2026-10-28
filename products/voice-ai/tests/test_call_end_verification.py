import base64
import io
import unittest
import wave
from unittest.mock import patch

import requests

from app.services.call_end_verification import verify_caller_ending
from app.services.conversation_policy_service import build_response_instruction
from app.services.groq_service import ANALYSIS_PROMPT
from app.services.conversation_end import farewell_instruction


class CallerEndingTests(unittest.TestCase):
    @patch("app.services.call_end_verification.requests.post")
    def test_question_audio_rejects_false_realtime_goodbye(self, post):
        post.return_value.json.return_value = {"choices": [{"message": {"content":
            '{"end_confirmed": false, "caller_words": "Whose number is that? I need your office location."}'}}]}
        result = verify_caller_ending(b"\xff" * 8000, "tenant-key")
        self.assertFalse(result["end_confirmed"])
        self.assertIn("office", result["caller_words"])
        payload = post.call_args.kwargs["json"]
        self.assertNotIn("thank you", payload["messages"][1].__str__())
        wav_bytes = base64.b64decode(payload["messages"][1]["content"][0]["input_audio"]["data"])
        with wave.open(io.BytesIO(wav_bytes)) as wav:
            self.assertEqual((wav.getnchannels(), wav.getframerate(), wav.getnframes()), (1, 8000, 8000))

    @patch("app.services.call_end_verification.requests.post")
    def test_actual_caller_closing_is_allowed(self, post):
        post.return_value.json.return_value = {"choices": [{"message": {"content":
            '{"end_confirmed": true, "caller_words": "No, thank you."}'}}]}
        self.assertTrue(verify_caller_ending(b"\xff" * 8000, "tenant-key")["end_confirmed"])

    @patch("app.services.call_end_verification.requests.post")
    def test_timeout_malformed_and_truthy_strings_cannot_hang_up(self, post):
        post.side_effect = requests.Timeout()
        self.assertFalse(verify_caller_ending(b"\xff", "tenant-key")["end_confirmed"])
        post.side_effect = None
        for content in ('not json', '{"end_confirmed": "true", "caller_words": "bye"}',
                        '{"end_confirmed": true, "caller_words": ""}', 'null'):
            with self.subTest(content=content):
                post.return_value.json.return_value = {"choices": [{"message": {"content": content}}]}
                self.assertFalse(verify_caller_ending(b"\xff", "tenant-key")["end_confirmed"])

    def test_corrections_and_unfinished_contact_requests_are_in_turn_policy(self):
        for language in ("english", "tamil"):
            policy = build_response_instruction(language, "Whose number is that?")
            self.assertIn("tomorrow 11 AM", policy)
            self.assertIn("whose number", policy)
            self.assertIn("courier/cruise", policy)
        for language in ("english", "tamil"):
            callback = build_response_instruction(language, "Call me tomorrow 11 AM, not today 6 PM")
            self.assertIn("correction replaces", callback)
        self.assertIn("year shorthand", ANALYSIS_PROMPT)
        self.assertIn("ending as uncertain", ANALYSIS_PROMPT)

    def test_farewell_does_not_add_an_unrequested_callback(self):
        for language in ("english", "tamil"):
            instruction = farewell_instruction(language)
            self.assertIn("Do not promise", instruction)
            self.assertNotIn("Our counsellor will call", instruction)


if __name__ == "__main__":
    unittest.main()
