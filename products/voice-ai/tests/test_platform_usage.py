"""20 Nov 2026: platform admin sees tokens and cost for every workspace (ours included)."""

import os
import unittest
from datetime import datetime
from unittest.mock import patch

from fastapi import HTTPException

from app.api import platform_admin as pa


class FakeCursor:
    def __init__(self, results):
        self.results = list(results)
        self.queries = []

    def execute(self, sql, params=None):
        self.queries.append((sql, params))
        # pymysql formats with `sql % params`: a stray % would break it live.
        if params:
            sql % tuple("x" for _ in params)

    def fetchall(self):
        return self.results.pop(0)


class FakeDb:
    def __init__(self, *results):
        self.cur = FakeCursor(results)

    def cursor(self):
        return self.cur


TENANTS = [
    {"id": 7, "name": "Acme", "slug": "acme"},
    {"id": 42, "name": "DigiDARA", "slug": "digidara"},
    {"id": 9, "name": "Idle Co", "slug": "idle"},
]
CALLS = [
    {"tenant_id": 7, "calls": 3, "minutes": 10, "input_audio_tokens": 1000, "output_audio_tokens": 0,
     "input_text_tokens": 5000, "output_text_tokens": 300, "transcription_tokens": 700,
     "cached_tokens": 4000, "openai_usd": 0.5, "telephony_usd": 0.2},
    {"tenant_id": 42, "calls": 1, "minutes": 2, "input_audio_tokens": 100, "output_audio_tokens": 0,
     "input_text_tokens": 900, "output_text_tokens": 50, "transcription_tokens": 80,
     "cached_tokens": 0, "openai_usd": 0.1, "telephony_usd": 0.04},
]
SHARED = [
    {"tenant_id": 7, "voice_usd": 0.3, "voice_characters": 1200, "other_ai_usd": 0.0, "other_ai_requests": 4},
    {"tenant_id": 9, "voice_usd": 0.0, "voice_characters": 0, "other_ai_usd": 0.01, "other_ai_requests": 1},
]


class CollectTenantUsageTests(unittest.TestCase):
    def collect(self):
        db = FakeDb(TENANTS, CALLS, SHARED)
        with patch.dict(os.environ, {"PLATFORM_ADMIN_TENANT_IDS": "42"}):
            rows = pa.collect_tenant_usage(db, datetime(2026, 11, 1), datetime(2026, 12, 1))
        return {r["id"]: r for r in rows}, rows, db

    def test_every_workspace_listed_and_ours_marked(self):
        by_id, rows, _ = self.collect()
        self.assertEqual(set(by_id), {7, 42, 9})
        self.assertTrue(by_id[42]["is_own"])
        self.assertFalse(by_id[7]["is_own"])

    def test_tokens_include_speech_to_text_but_not_double_count_cached(self):
        by_id, _, _ = self.collect()
        self.assertEqual(by_id[7]["total_tokens"], 1000 + 5000 + 300 + 700)
        self.assertEqual(by_id[7]["cached_tokens"], 4000)

    def test_cost_adds_openai_voice_phone_and_other_ai(self):
        by_id, _, _ = self.collect()
        self.assertAlmostEqual(by_id[7]["total_usd"], 0.5 + 0.3 + 0.2)
        self.assertAlmostEqual(by_id[7]["total_inr"], 1.0 * pa.USD_TO_INR)
        self.assertAlmostEqual(by_id[7]["inr_per_minute"], 8.5)
        self.assertAlmostEqual(by_id[9]["total_usd"], 0.01)  # no calls, still billed for AI
        self.assertIsNone(by_id[9]["inr_per_minute"])

    def test_highest_cost_first(self):
        _, rows, _ = self.collect()
        self.assertEqual([r["id"] for r in rows], [7, 42, 9])

    def test_realtime_shared_rows_are_not_counted_twice(self):
        _, _, db = self.collect()
        shared_sql = db.cur.queries[2][0]
        self.assertIn("NOT IN ('speech_synthesis','realtime')", shared_sql)

    def test_queries_are_bounded_by_the_period(self):
        _, _, db = self.collect()
        for sql, params in db.cur.queries[1:]:
            self.assertIn("created_at >= %s", sql)
            self.assertEqual(params, (datetime(2026, 11, 1), datetime(2026, 12, 1)))


class UsageRangeTests(unittest.TestCase):
    def test_end_day_is_inclusive(self):
        since, until = pa.usage_range("2026-11-01", "2026-11-19")
        self.assertEqual((since, until), (datetime(2026, 11, 1), datetime(2026, 11, 20)))

    def test_bad_dates_are_rejected(self):
        for start, end in (("nope", None), ("2026-11-10", "2026-11-01")):
            with self.assertRaises(HTTPException):
                pa.usage_range(start, end)


class EndpointTests(unittest.TestCase):
    def test_totals_and_own_workspace_cost(self):
        db = FakeDb(TENANTS, CALLS, SHARED)
        with patch.dict(os.environ, {"PLATFORM_ADMIN_TENANT_IDS": "42"}):
            body = pa.tenant_usage("2026-11-01", "2026-11-30", admin={}, db=db)
        self.assertEqual(body["totals"]["calls"], 4)
        self.assertEqual(body["totals"]["total_tokens"], 7000 + 1130)
        self.assertAlmostEqual(body["totals"]["own_total_inr"], 0.14 * pa.USD_TO_INR)
        self.assertEqual((body["from"], body["to"]), ("2026-11-01", "2026-11-30"))

    def test_route_is_platform_admin_only(self):
        route = next(r for r in pa.router.routes if r.path == "/platform/usage")
        deps = [d.call for d in route.dependant.dependencies]
        self.assertIn(pa.current_platform_admin, deps)


if __name__ == "__main__":
    unittest.main()
