import json
import unittest
from unittest.mock import MagicMock, patch

from app.services import crm_outbox_service


class CrmOutboxTests(unittest.TestCase):
    def test_enqueue_uses_stable_call_idempotency_key(self):
        db = MagicMock()
        db.cursor.return_value.lastrowid = 11
        crm_outbox_service.enqueue_completed_call(db, {
            "id": 77, "tenant_id": 9, "customer_id": 4, "summary": "summary",
            "qualification": "qualified", "lead_score": 80,
        })
        sql, params = db.cursor.return_value.execute.call_args.args
        self.assertIn("INSERT IGNORE", sql)
        self.assertEqual("voice.call.completed:77", params[1])
        self.assertEqual("77", params[2])
        self.assertEqual(9, json.loads(params[3])["tenant_id"])

    @patch.dict("os.environ", {}, clear=True)
    def test_no_configuration_keeps_events_pending_for_later_retry(self):
        self.assertEqual(0, crm_outbox_service.deliver_pending(MagicMock()))


if __name__ == "__main__":
    unittest.main()
