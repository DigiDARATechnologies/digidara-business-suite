import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.pop("GROQ_API_KEY", None)
os.environ.pop("Grok_API_Key", None)

from services import ai_hr_service


class AIHRServiceImportTests(unittest.TestCase):
    def test_module_imports_and_handles_simple_question(self):
        self.assertTrue(hasattr(ai_hr_service, "AIWebsiteAssistant"))
        result = ai_hr_service.AIWebsiteAssistant.handle("hello", [])
        self.assertIn("response", result)
        self.assertIn("intent", result)


if __name__ == "__main__":
    unittest.main()
