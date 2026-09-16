import unittest
from unittest.mock import MagicMock, patch

from app.api.openai_realtime import knowledge_query_for_turn
from app.services import receptionist_service
from app.services import calendar_service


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
    def test_unconfigured_tenant_never_uses_a_global_calendar(self):
        db = MagicMock()
        db.cursor.return_value.fetchone.return_value = None
        with self.assertRaises(calendar_service.CalendarError) as raised:
            calendar_service.check_availability(
                db, 21, "2026-10-01T10:00:00+05:30", "2026-10-01T10:30:00+05:30"
            )
        self.assertEqual("not_connected", raised.exception.category)


if __name__ == "__main__":
    unittest.main()
