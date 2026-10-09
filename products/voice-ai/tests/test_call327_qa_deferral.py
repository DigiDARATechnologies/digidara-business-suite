"""Call 327 (9 Oct 2026): canned "the counselor will confirm the syllabus" answers
were spoken instead of the knowledge base's real syllabus."""

import unittest

from app.services.campaign_qa_service import is_deferral_answer


class DeferralTests(unittest.TestCase):
    def test_counsellor_deferrals_are_detected(self):
        for text in (
            "I can explain the general idea, but the counselor can provide the latest confirmed syllabus.",
            "I don't have the exact course duration, but the counselor can share the confirmed details.",
            "I can't give exact fee details, but our course counselor can provide the latest information for you.",
            "The counselor can provide the latest information about certification.",
        ):
            self.assertTrue(is_deferral_answer(text), text)

    def test_real_answers_are_kept(self):
        for text in (
            "Our courses are offered online, offline, and in hybrid modes.",
            "Yes, we offer resume help, mock interviews, mentorship, and referrals through partners.",
            "If you want, I can arrange for a counselor to contact you with enrollment details.",
            "Prompt Engineering means giving clear, effective instructions to AI.",
        ):
            self.assertFalse(is_deferral_answer(text), text)


if __name__ == "__main__":
    unittest.main()
