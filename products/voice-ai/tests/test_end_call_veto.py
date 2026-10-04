"""Real call 230 (2026-10-04): the caller said only "ஹலோ" (checking the line)
and the model ended the call as not-interested. The server now vetoes an
end_call that the caller's latest words don't support."""

import unittest

from app.services.conversation_policy_service import should_block_end_call


class EndCallVetoTests(unittest.TestCase):
    def test_presence_check_never_ends_the_call(self):
        for text in ("ஹலோ.", "Hello?", "hello hello", "are you there?", "ஹலோ ஹலோ"):
            for reason in ("customer_not_interested", "customer_goodbye", "other"):
                self.assertTrue(should_block_end_call(text, reason, "tamil"), (text, reason))

    def test_bare_ok_is_not_not_interested(self):
        for text in ("ok", "ஓகே", "சரி"):
            self.assertTrue(should_block_end_call(text, "customer_not_interested", "tamil"), text)

    def test_real_end_signals_are_left_to_the_model(self):
        for text, reason in (
            ("சரி ஓகே தாங்க்யூ", "customer_goodbye"),
            ("not interested", "customer_not_interested"),
            ("bye", "customer_goodbye"),
            ("no", "customer_not_interested"),
            ("இல்ல", "customer_not_interested"),
            ("don't call again", "customer_do_not_call"),
            ("ok", "customer_goodbye"),
        ):
            self.assertFalse(should_block_end_call(text, reason, "tamil"), (text, reason))

    def test_empty_transcript_is_not_vetoed(self):
        self.assertFalse(should_block_end_call("", "customer_goodbye"))


if __name__ == "__main__":
    unittest.main()
