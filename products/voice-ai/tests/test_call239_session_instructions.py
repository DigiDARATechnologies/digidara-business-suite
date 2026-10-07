"""Real call 239 (2026-10-05): the whole knowledge base was loaded into the
session, yet on a Tamil call the model said it had no course list and no
office address, and invented "software, data, cloud" courses.

A response.create "instructions" REPLACES the session instructions for that
response. Every reply the server starts must therefore carry the session
instructions (policy, campaign, knowledge base, branches) plus its own part.
"""

import re
import unittest
from pathlib import Path

SOURCE = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")


class SessionInstructionsReachEveryReplyTests(unittest.TestCase):
    def test_every_reply_instruction_carries_the_session_instructions(self):
        sites = re.findall(r'"instructions":\s*([^\n]*)', SOURCE)
        self.assertGreaterEqual(len(sites), 9)
        session = [s for s in sites if s.strip() == "instructions,"]
        self.assertEqual(len(session), 1, "the session.update itself")
        for site in sites:
            if site.strip() == "instructions,":
                continue
            with self.subTest(site=site[:60]):
                self.assertTrue(
                    site.startswith("with_session_instructions("),
                    "a response.create instruction would replace the session's "
                    "knowledge base, campaign and rules",
                )

    def test_session_part_comes_first_so_it_stays_cached(self):
        self.assertIn(
            'return f"{instructions}\\n\\nFOR THIS REPLY:\\n{reply_instruction}{script_rule}"',
            SOURCE,
        )


if __name__ == "__main__":
    unittest.main()
