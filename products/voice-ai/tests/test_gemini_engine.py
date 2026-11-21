"""21 Nov 2026: Gemini is the AI engine for every workspace (gemini_engine.py)."""

import os
import unittest
from unittest.mock import MagicMock, patch

from app.services import gemini_engine as ge

NO_KEYS = {"GEMINI_LIVE_API_KEY": "", "GEMINI_API_KEY": "", "GOOGLE_API_KEY": "", "GEMINI_API_KEYS": "",
           "VOICE_CALL_ENGINE": "", "PLATFORM_ADMIN_TENANT_IDS": "42"}


class SwitchTests(unittest.TestCase):
    def test_gemini_is_the_default(self):
        with patch.dict(os.environ, {"VOICE_CALL_ENGINE": ""}):
            self.assertTrue(ge.gemini_engine_on())
        with patch.dict(os.environ, {"VOICE_CALL_ENGINE": "OpenAI  # back"}):
            self.assertFalse(ge.gemini_engine_on())

    def test_openai_engine_means_no_gemini_text_key(self):
        with patch.dict(os.environ, {**NO_KEYS, "GEMINI_API_KEY": "srv", "VOICE_CALL_ENGINE": "openai"}):
            self.assertEqual(ge.gemini_text_key(object(), 5), "")

    def test_server_key_order(self):
        with patch.dict(os.environ, {**NO_KEYS, "GEMINI_API_KEYS": "a, b"}):
            self.assertEqual(ge.server_gemini_key(), "a")
        with patch.dict(os.environ, {**NO_KEYS, "GEMINI_API_KEYS": "a", "GEMINI_LIVE_API_KEY": "live"}):
            self.assertEqual(ge.server_gemini_key(), "live")


class ChatTests(unittest.TestCase):
    def test_openai_style_payload_goes_to_gemini_with_headroom(self):
        response = MagicMock()
        response.json.return_value = {"choices": [{"message": {"content": "hi"}}]}
        with patch.dict(os.environ, {"GEMINI_TEXT_MODEL": "", "GEMINI_TEXT_REASONING_EFFORT": ""}), \
             patch("httpx.post", return_value=response) as post:
            text = ge.chat_text("AIzaKEY", [{"role": "user", "content": "q"}], max_tokens=300)
        self.assertEqual(text, "hi")
        url = post.call_args.args[0]
        body = post.call_args.kwargs["json"]
        self.assertEqual(url, ge.GEMINI_OPENAI_URL)
        self.assertEqual(post.call_args.kwargs["headers"]["Authorization"], "Bearer AIzaKEY")
        self.assertEqual(body["model"], "gemini-flash-latest")
        self.assertEqual(body["max_tokens"], 1800)
        self.assertEqual(body["reasoning_effort"], "low")


class TextFeatureTests(unittest.TestCase):
    def test_post_call_analysis_uses_gemini(self):
        from app.services import groq_service
        with patch.object(ge, "gemini_text_key", return_value="AIzaKEY"), \
             patch.object(ge, "chat_text", return_value='{"summary": "ok"}') as chat, \
             patch("httpx.Client") as openai_http:
            result = groq_service._chat_completion_via_openai([{"role": "user", "content": "x"}])
        self.assertEqual(result, '{"summary": "ok"}')
        openai_http.assert_not_called()
        self.assertEqual(chat.call_args.args[0], "AIzaKEY")

    def test_dashboard_assistant_uses_gemini_tools(self):
        from app.api import chat
        with patch.object(ge, "gemini_text_key", return_value="AIzaKEY"), \
             patch.object(ge, "chat_completion", return_value={"choices": [{"message": {"content": "5 calls"}}]}) as cc, \
             patch("httpx.post") as openai_post:
            msg = chat._assistant_completion([{"role": "user", "content": "how many calls"}])
        self.assertEqual(msg, {"content": "5 calls"})
        openai_post.assert_not_called()
        self.assertIn("tools", cc.call_args.args[1])


if __name__ == "__main__":
    unittest.main()
