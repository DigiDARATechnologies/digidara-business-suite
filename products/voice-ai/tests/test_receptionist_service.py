import unittest
from unittest.mock import MagicMock, patch

from app.api.openai_realtime import knowledge_query_for_turn
from app.services import receptionist_service
from app.services.calendar_service import book_appointment, get_available_slots


class ReceptionistRoutingTests(unittest.TestCase):
    def test_number_lookup_normalizes_provider_phone_format(self):
        db = MagicMock()
        db.cursor.return_value.fetchone.return_value = {"id": 4, "tenant_id": 21}
        item = receptionist_service.get_receptionist_by_number(db, "+91 98765-43210")
        self.assertEqual(21, item["tenant_id"])
        sql, params = db.cursor.return_value.execute.call_args.args
        self.assertIn("enabled=TRUE", sql)
        self.assertEqual(("919876543210",), params)

    def test_current_question_wins_over_historical_course(self):
        query = knowledge_query_for_turn(
            "I want GenAI course information", {"investigated_course": "Digital Marketing"}
        )
        self.assertEqual("I want GenAI course information", query)
        self.assertNotIn("Digital Marketing", query)


class CalendarTruthfulnessTests(unittest.TestCase):
    @patch("app.services.calendar_service.get_calendar_token", side_effect=RuntimeError("offline"))
    def test_unavailable_calendar_never_returns_mock_booking(self, _token):
        self.assertIn("unavailable", book_appointment("Asha", "tomorrow 10am").lower())
        self.assertNotIn("success", get_available_slots().lower())


if __name__ == "__main__":
    unittest.main()
