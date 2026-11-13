import unittest

from app.services import sales_playbook, conversation_policy_service, groq_service
import inspect


class TeamFollowupCallbackRuleTests(unittest.TestCase):
    """Call 471: bot promised a team check but never asked a callback time."""

    def test_playbook_requires_callback_time_on_team_followup(self):
        src = inspect.getsource(sales_playbook)
        self.assertIn("TEAM FOLLOW-UP RULE", src)
        self.assertIn("எப்போ call பண்ணலாம்", src)

    def test_turn_policy_asks_callback_time_when_team_will_check(self):
        src = inspect.getsource(conversation_policy_service)
        self.assertIn("team can call them", src)
        self.assertIn("எப்போ call பண்ணலாம்", src)

    def test_post_call_analysis_tracks_promised_team_followup(self):
        self.assertIn("team follow-up is owed", inspect.getsource(groq_service))


if __name__ == "__main__":
    unittest.main()


class CallbackCorrectionRuleTests(unittest.TestCase):
    def test_corrected_callback_time_replaces_old_one(self):
        # Call 478: caller said "6 today", then "no, next week"; the bot kept 6 pm.
        from app.services.sales_playbook import sales_playbook
        text = sales_playbook({"internship_or_course": "course"}, "tamil")
        self.assertIn("use only the newest one", text)
        self.assertIn("never repeat a time they rejected", text)


class CallbackClosingFlowTests(unittest.TestCase):
    def test_confirm_once_then_anything_else_then_end(self):
        # User request 13 Nov 2026 after call 478.
        from app.services.sales_playbook import sales_playbook
        text = sales_playbook({"internship_or_course": "course"}, "tamil")
        flow = text[text.index("CALLBACK CLOSING FLOW"):]
        confirm = flow.index("confirm it ONCE")
        anything = flow.index("இன்னும் ஏதாவது வேணுமா?")
        end = flow.index("end_call")
        self.assertLess(confirm, anything)
        self.assertLess(anything, end)
