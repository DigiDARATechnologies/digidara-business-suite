"""20 Nov 2026: select several workspaces and delete them; see why a call used its tokens."""

import os
import unittest
from datetime import datetime
from unittest.mock import patch

from fastapi import HTTPException
from pydantic import ValidationError

from app.api import platform_admin as pa
from app.services import number_slot_service


class Cursor:
    def __init__(self, tenants=None, rows=None):
        self.tenants = tenants or {}
        self.rows = rows
        self.executed = []
        self._last = None

    def execute(self, sql, params=None):
        self.executed.append((sql, params))
        if params:
            sql % tuple("x" for _ in params)  # pymysql formatting must not break
        if sql.startswith("SELECT id, name, slug, status"):
            self._last = self.tenants.get(params[0])

    def fetchone(self):
        return self._last

    def fetchall(self):
        return self.rows


class Db:
    def __init__(self, **kw):
        self.cur = Cursor(**kw)
        self.commits = 0

    def cursor(self):
        return self.cur

    def commit(self):
        self.commits += 1


def t(tid, **kw):
    return {"id": tid, "name": f"WS {tid}", "slug": f"ws-{tid}", "status": "active",
            "subscription_status": "pending_approval", **kw}


class BulkDeleteTests(unittest.TestCase):
    def run_bulk(self, ids, tenants, confirm="DELETE", numbers_for=()):
        db = Db(tenants=tenants)
        held = lambda _db, tid: [{"provisioned_number": "x"}] if tid in numbers_for else []
        with patch.dict(os.environ, {"PLATFORM_ADMIN_TENANT_IDS": "42"}), \
             patch.object(number_slot_service, "numbers_held", side_effect=held), \
             patch.object(number_slot_service, "live_slot_count", return_value=0):
            body = pa.BulkDeleteIn(tenant_ids=ids, confirm=confirm)
            return pa.bulk_delete_workspaces(body, admin={"id": 1}, db=db), db

    def test_deletes_safe_ones_and_reports_refused_ones(self):
        tenants = {1: t(1), 2: t(2, subscription_status="active"), 3: t(3), 42: t(42), 5: t(5, status="deleted")}
        result, db = self.run_bulk([1, 2, 3, 42, 5, 999], tenants, numbers_for={3})
        by_id = {r["id"]: r for r in result["results"]}
        self.assertTrue(by_id[1]["deleted"])
        self.assertIn("paid plan", by_id[2]["reason"])
        self.assertIn("phone numbers", by_id[3]["reason"])
        self.assertIn("own workspace", by_id[42]["reason"])
        self.assertEqual(by_id[5]["reason"], "Already deleted.")
        self.assertEqual(by_id[999]["reason"], "Workspace not found.")
        self.assertEqual((result["deleted"], result["refused"]), (1, 5))
        updates = [p for s, p in db.cur.executed if s.startswith("UPDATE tenants SET status")]
        self.assertEqual(updates, [(pa.DELETED_STATUS, 1)])

    def test_each_delete_committed_on_its_own(self):
        result, db = self.run_bulk([1, 2], {1: t(1), 2: t(2)})
        self.assertEqual(result["deleted"], 2)
        self.assertEqual(db.commits, 2)

    def test_duplicates_handled_once(self):
        result, _ = self.run_bulk([1, 1, 1], {1: t(1)})
        self.assertEqual(len(result["results"]), 1)

    def test_must_type_delete(self):
        with self.assertRaises(HTTPException) as ctx:
            self.run_bulk([1], {1: t(1)}, confirm="yes")
        self.assertEqual(ctx.exception.status_code, 422)

    def test_list_bounds(self):
        with self.assertRaises(ValidationError):
            pa.BulkDeleteIn(tenant_ids=[], confirm="DELETE")
        with self.assertRaises(ValidationError):
            pa.BulkDeleteIn(tenant_ids=list(range(pa.BULK_DELETE_MAX + 1)), confirm="DELETE")

    def test_route_is_platform_admin_only(self):
        route = next(r for r in pa.router.routes if r.path == "/platform/tenants/bulk-delete")
        self.assertIn(pa.current_platform_admin, [d.call for d in route.dependant.dependencies])


class CallTokenBreakdownTests(unittest.TestCase):
    def test_per_turn_cached_share_and_total(self):
        rows = [{"id": 900, "created_at": datetime(2026, 11, 19, 10), "language": "tamil", "seconds": 240,
                 "input_text_tokens": 140000, "input_audio_tokens": 6000, "output_text_tokens": 1500,
                 "output_audio_tokens": 0, "cached_text_tokens": 105000, "instruction_tokens": 8000,
                 "caller_turns": 14, "transcription_tokens": 700, "openai_usd": 0.35}]
        db = Db(rows=rows)
        [c] = pa.call_token_breakdown(db, 54)
        self.assertEqual(c["minutes"], 4.0)
        self.assertEqual(c["tokens_per_turn"], 10000)
        self.assertEqual(c["cached_pct"], 75)
        self.assertEqual(c["total_tokens"], 140000 + 6000 + 1500 + 700)
        self.assertAlmostEqual(c["openai_inr"], round(0.35 * pa.USD_TO_INR, 2))
        sql, params = db.cur.executed[0]
        self.assertIn("prompt_estimate.total_estimated_tokens", sql)
        self.assertEqual(params, (54, 25))

    def test_no_turns_no_division(self):
        rows = [{"id": 1, "created_at": None, "language": None, "seconds": 0, "input_text_tokens": 0,
                 "input_audio_tokens": 0, "output_text_tokens": 0, "output_audio_tokens": 0,
                 "cached_text_tokens": 0, "instruction_tokens": 0, "caller_turns": 0,
                 "transcription_tokens": 0, "openai_usd": 0}]
        [c] = pa.call_token_breakdown(Db(rows=rows), 1)
        self.assertIsNone(c["tokens_per_turn"])
        self.assertEqual(c["cached_pct"], 0)


if __name__ == "__main__":
    unittest.main()
