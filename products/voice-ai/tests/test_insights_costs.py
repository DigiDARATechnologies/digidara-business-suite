import os
import unittest
from decimal import Decimal
from unittest.mock import MagicMock, patch

from app.api.insights import usage_summary


class InsightsCostPresentationTests(unittest.TestCase):
    def test_usage_summary_keeps_provider_costs_and_rates_separate(self):
        db = MagicMock()
        cursor = db.cursor.return_value
        cursor.fetchone.return_value = {
            "calls": 3,
            "seconds": 720,
            "tokens": 148337,
            "openai_usd": Decimal("0.70316548"),
            "telephony_usd": Decimal("0.09"),
        }
        cursor.fetchall.side_effect = [[], [{
            "id": 1,
            "name": "dhanush",
            "calls": 3,
            "seconds": 720,
            "tokens": 148337,
            "openai_usd": Decimal("0.70316548"),
            "telephony_usd": Decimal("0.09"),
        }], [{"provider": "openai", "service": "text_generation", "requests": 2,
              "quantity": Decimal("2"), "estimated_cost_usd": Decimal("0.01")}]]

        with patch.dict(
            os.environ,
            {"USD_TO_INR_RATE": "96.16", "PLIVO_USD_TO_INR_RATE": "80"},
            clear=False,
        ):
            result = usage_summary(admin={"tenant_id": 9}, db=db)

        self.assertEqual(result["openai_estimated_inr"], 67.62)
        self.assertEqual(result["plivo_recorded_inr"], 7.2)
        self.assertEqual(result["total_estimated_inr"], 74.82)
        self.assertEqual(result["total_inr"], 74.82)
        self.assertEqual(result["customers"][0]["total_estimated_inr"], 74.82)
        # totals, customers, shared services + voice totals and voice per call
        self.assertEqual(cursor.execute.call_count, 5)
        self.assertEqual(result["shared_services"][0]["provider"], "openai")


if __name__ == "__main__":
    unittest.main()
