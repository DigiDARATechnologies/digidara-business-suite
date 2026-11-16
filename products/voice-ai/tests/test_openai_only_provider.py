import importlib
import os
import unittest
from unittest.mock import patch


class OpenAIOnlyProviderTests(unittest.TestCase):
    def _reload(self, **env):
        with patch.dict(os.environ, env, clear=False):
            from app.services import groq_service, lead_extraction_service
            importlib.reload(groq_service)
            importlib.reload(lead_extraction_service)
            return groq_service, lead_extraction_service

    def tearDown(self):
        os.environ.pop("VOICE_AI_USE_GROQ", None)
        self._reload()

    def test_groq_key_is_ignored_unless_opted_in(self):
        groq_service, lead_extraction = self._reload(GROQ_API_KEY="gsk_test", VOICE_AI_USE_GROQ="")
        self.assertIsNone(groq_service.client)
        self.assertIsNone(groq_service.async_client)
        self.assertIsNone(lead_extraction.client)

    def test_playground_reply_goes_to_openai(self):
        groq_service, _ = self._reload(GROQ_API_KEY="gsk_test", VOICE_AI_USE_GROQ="")
        with patch.object(groq_service, "_chat_completion_via_openai", return_value="From OpenAI") as openai:
            reply = groq_service.generate_response("RETRIEVED KNOWLEDGE:\nGoa 6N/7D", "Goa?", language="english")
        openai.assert_called_once()
        self.assertEqual(reply, "From OpenAI")

    def test_opt_in_still_enables_groq(self):
        groq_service, _ = self._reload(GROQ_API_KEY="gsk_test", VOICE_AI_USE_GROQ="1")
        self.assertIsNotNone(groq_service.client)


if __name__ == "__main__":
    unittest.main()
