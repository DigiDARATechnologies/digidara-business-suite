import unittest

from app.services.tamil_register import (
    detect_tamil_register,
    tamil_register_instruction,
)


class TamilRegisterTests(unittest.TestCase):
    def test_detects_tamil_dominant_turn(self):
        self.assertEqual(
            detect_tamil_register("எனக்கு இந்த கோர்ஸ் பற்றி முழுசா சொல்லுங்க"),
            "tamil",
        )
        self.assertEqual(
            detect_tamil_register("எனக்கு AI course வேணும்"),
            "tamil",
        )

    def test_detects_spoken_tanglish_transcript(self):
        self.assertEqual(
            detect_tamil_register("enakku AI course fees and duration sollunga"),
            "tanglish",
        )

    def test_detects_mixed_register(self):
        self.assertEqual(
            detect_tamil_register(
                "எனக்கு AI course online batch timing பற்றி சொல்லுங்க"
            ),
            "mixed",
        )

    def test_register_instructions_preserve_tamil_identity(self):
        tamil = tamil_register_instruction("தமிழ்ல பேசுங்க")
        tanglish = tamil_register_instruction("tanglish la explain pannunga")
        mixed = tamil_register_instruction("இந்த course online mode இருக்கா")
        self.assertIn("mainly in natural spoken Tamil", tamil)
        self.assertIn("Tamil Nadu Tanglish", tanglish)
        self.assertIn("balanced spoken Tamil/Tanglish", mixed)
        self.assertIn("audio as the primary signal", tamil)

    def test_mixed_register_explicitly_forbids_a_fully_english_reply(self):
        """Regression test for a real call (org 13) where a heavily
        English-mixed customer question ("interview process and also job
        placementsக்கான opportunities develop பண்ணித் தருவாங்களா") caused the
        assistant to answer an entire sentence in plain English mid-Tamil-call,
        and the customer had to ask "won't you speak in Tamil?". The mixed
        branch previously only said not to *increase* English beyond the
        caller's style, unlike the tanglish branch's explicit ban."""
        mixed = tamil_register_instruction(
            "எனக்கு அல்ரெடி ஸ்கில்ஸ் என்று project experience இருக்கு. "
            "interview process and also job placementsக்கான opportunities "
            "develop பண்ணித் தருவாங்களா DigiDara Technologiesல?"
        )
        self.assertEqual("mixed", detect_tamil_register(
            "எனக்கு அல்ரெடி ஸ்கில்ஸ் என்று project experience இருக்கு. "
            "interview process and also job placementsக்கான opportunities "
            "develop பண்ணித் தருவாங்களா DigiDara Technologiesல?"
        ))
        self.assertIn("never answer in a fully English sentence", mixed)


    def test_every_register_includes_a_concrete_casual_style_example(self):
        """Real user feedback (2026-08-27): calls still sounded like formal
        written Tamil despite the abstract "natural spoken Tamil, avoid
        formal literary Tamil" instruction already in place -- an abstract
        style description alone wasn't landing. Added a concrete example
        utterance showing loose, conversational code-switching so the model
        has an actual target to pattern-match, not just a description."""
        for transcript in (
            "தமிழ்ல பேசுங்க",  # tamil
            "இந்த course online mode இருக்கா",  # mixed
            "tanglish la explain pannunga",  # tanglish
        ):
            with self.subTest(transcript=transcript):
                instruction = tamil_register_instruction(transcript)
                self.assertIn("ordinary Tamil Nadu person chatting", instruction)
                self.assertIn("not textbook-correct, grammatically stiff Tamil", instruction)

    def test_every_register_lists_spoken_over_written_word_choices(self):
        """Calls 229-235 (2026-10-04) still used written Tamil such as
        "பாடநெறி", "இருக்கிறது" and "தயவு செய்து" despite the style example."""
        for transcript in ("தமிழ்ல பேசுங்க", "இந்த course online mode இருக்கா", "tanglish la explain pannunga"):
            with self.subTest(transcript=transcript):
                instruction = tamil_register_instruction(transcript)
                self.assertIn("course (not பாடநெறி)", instruction)
                self.assertIn("இருக்கு (not இருக்கிறது)", instruction)
                self.assertIn("drop தயவு செய்து", instruction)


if __name__ == "__main__":
    unittest.main()
