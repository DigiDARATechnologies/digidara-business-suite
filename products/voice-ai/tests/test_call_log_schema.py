"""Voice AI bug tracker: "inbound call/conversation not appearing in the
Inbound section or Call History" -- calls were always logged correctly
(call_logs.call_direction), but CallLogResponse never returned that column
to the frontend, so the Call History page had no way to tell an inbound
call from an outbound one, or filter by it. Confirmed by reading real
server data: the database was always correct; only the API response was
missing the field."""

import unittest

from app.schemas.call_log import CallLogResponse


class CallLogDirectionFieldTests(unittest.TestCase):
    def test_call_direction_is_a_response_field(self):
        self.assertIn("call_direction", CallLogResponse.model_fields)

    def test_call_direction_round_trips_both_values(self):
        for value in ("inbound", "outbound"):
            row = {"id": 1, "call_direction": value}
            self.assertEqual(CallLogResponse(**row).call_direction, value)

    def test_call_direction_defaults_to_none_for_old_rows(self):
        """A row created before this column existed must not error out --
        it just has nothing to show in the new Direction column."""
        self.assertIsNone(CallLogResponse(id=1).call_direction)


if __name__ == "__main__":
    unittest.main()
