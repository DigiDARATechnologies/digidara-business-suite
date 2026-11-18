import os
import unittest
from unittest.mock import MagicMock, patch

from app.api.plivo import _skip_language_prompt, answer


class SkipLanguagePromptFlagTests(unittest.TestCase):
    def test_off_by_default(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(_skip_language_prompt())

    def test_on_for_truthy_values(self):
        for value in ("1", "true", "TRUE", "yes", "on"):
            with self.subTest(value=value):
                with patch.dict(os.environ, {"SKIP_LANGUAGE_PROMPT": value}, clear=True):
                    self.assertTrue(_skip_language_prompt())

    def test_off_for_other_values(self):
        with patch.dict(os.environ, {"SKIP_LANGUAGE_PROMPT": "false"}, clear=True):
            self.assertFalse(_skip_language_prompt())


class AnswerRouteLanguagePromptTests(unittest.IsolatedAsyncioTestCase):
    async def test_signed_machine_answer_hangs_up_without_ai_stream(self):
        db = MagicMock()
        # Machine hang-up is opt-in per workspace (off by default since 2026-11-18).
        with patch.dict(os.environ, {'PLIVO_MACHINE_HANGUP_TENANT_IDS': '7'}), \
             patch('app.api.plivo._signed_form', return_value={'Machine':'true','CallUUID':'call'}), \
             patch('app.api.plivo._bind', return_value={'id':11,'tenant_id':7}), \
             patch('app.api.plivo._stream_urls', return_value=('ws','record','status')):
            response=await answer(MagicMock(),customer_id=1,campaign_id=2,correlation_id='corr',db=db)
        self.assertIn('<Hangup/>',response.body.decode())
        self.assertNotIn('<Stream',response.body.decode())
        sql,params=db.cursor.return_value.execute.call_args.args
        self.assertIn('tenant_id=%s',sql)
        self.assertEqual(params,(11,7))
    """Verifies /answer's own branch, not the downstream telephony/session
    logic -- _signed_form and _bind are patched out since their own
    behavior (signature validation, DB binding) is exercised elsewhere."""

    async def _call_answer(self, env: dict) -> str:
        db = MagicMock()
        request = MagicMock()
        with patch.dict(os.environ, {**{"WEBHOOK_BASE_URL": "https://example.trycloudflare.com"}, **env}, clear=True):
            with patch("app.api.plivo._signed_form", return_value={}):
                with patch("app.api.plivo._bind", return_value=None):
                    response = await answer(
                        request, customer_id=1, campaign_id=2, correlation_id="corr-1", db=db,
                    )
        return response.body.decode("utf-8")

    async def test_plays_the_dtmf_menu_by_default(self):
        xml = await self._call_answer({})
        self.assertIn("<GetDigits", xml)
        self.assertIn("language-prompt-v2.wav", xml)

    async def test_skips_straight_to_the_stream_when_flag_is_on(self):
        """Opt-in testing convenience: no DTMF menu, straight into the AI
        stream using whatever language is already on the customer record."""
        xml = await self._call_answer({"SKIP_LANGUAGE_PROMPT": "true"})
        self.assertNotIn("<GetDigits", xml)
        self.assertNotIn("language-prompt-v2.wav", xml)
        self.assertIn("<Stream", xml)


if __name__ == "__main__":
    unittest.main()
