"""ClickUp (Kiruthika, Usage of Tokens): Usage & Billing did not reflect real usage.
- ElevenLabs speaks every call, but was logged as "1 call" with no characters/cost;
- calls recovered after a restart got "time since created" (hours) as duration.
"""

import inspect
import unittest
from unittest.mock import MagicMock, patch

from app.api import insights, openai_realtime
from app.database import db as db_module
from app.services import usage_cost_service as costs


class VoiceCostTests(unittest.TestCase):
    def test_elevenlabs_default_rate_and_override(self):
        self.assertAlmostEqual(costs.estimate_tts_cost_usd("elevenlabs", 1000), 0.22)
        with patch.dict("os.environ", {"ELEVENLABS_USD_PER_1K_CHARS": "0.30"}):
            self.assertAlmostEqual(costs.estimate_tts_cost_usd("ElevenLabs", 2000), 0.60)
        self.assertEqual(costs.estimate_tts_cost_usd("unknown", 5000), 0.0)

    def test_voice_is_part_of_the_total(self):
        out = costs.provider_cost_summary(1, 0, 1)
        self.assertEqual(out["total_estimated_inr"], round(out["openai_estimated_inr"] + out["voice_estimated_inr"], 2))
        self.assertGreater(out["voice_estimated_inr"], 0)

    def test_backfill_counts_only_what_the_ai_said(self):
        db = MagicMock()
        cur = db.cursor.return_value
        cur.fetchall.return_value = [{"id": 5, "provider": "elevenlabs",
                                      "transcript": "assistant: வணக்கம்\nuser: hello there\nassistant: bye"}]
        self.assertEqual(costs.backfill_tts_characters(db), 1)
        sql, params = cur.execute.call_args.args
        self.assertIn("unit='character'", sql)
        self.assertEqual(params[0], len("வணக்கம்") + len("bye"))
        self.assertEqual(params[2], 5)

    def test_live_calls_record_characters_not_one_call(self):
        source = inspect.getsource(openai_realtime)
        self.assertIn("tts_characters += len(item.text", source)
        self.assertIn("'speech_synthesis','call',%s,'character'", source)


class DurationTests(unittest.TestCase):
    def test_recovered_stale_calls_use_billed_time_not_hours_since_created(self):
        source = inspect.getsource(db_module)
        block = source[source.index("must never leave a call live forever"):]
        block = block[: block.index("SHOW COLUMNS FROM conversations")]
        self.assertNotIn("TIMESTAMPDIFF(SECOND,created_at,NOW())", block)
        self.assertIn("provider_bill_duration_seconds", block)


class UsagePageTests(unittest.TestCase):
    def test_summary_includes_voice_characters_and_cost(self):
        db = MagicMock()
        cur = db.cursor.return_value
        cur.fetchone.side_effect = [
            {"characters": 4000, "usd": 0.88},
            {"calls": 2, "seconds": 120, "tokens": 10, "openai_usd": 0.5, "telephony_usd": 0.01},
        ]
        cur.fetchall.side_effect = [[{"call_id": 1, "usd": 0.88}],
                                    [{"id": 1, "name": "R", "calls": 1, "seconds": 60, "tokens": 5,
                                      "openai_usd": 0.5, "telephony_usd": 0.01, "call_ids": "1"}], []]
        out = insights.usage_summary(admin={"tenant_id": 1}, db=db)
        self.assertEqual(out["voice_characters"], 4000)
        self.assertGreater(out["voice_estimated_inr"], 0)
        self.assertGreater(out["customers"][0]["voice_estimated_inr"], 0)


if __name__ == "__main__":
    unittest.main()
