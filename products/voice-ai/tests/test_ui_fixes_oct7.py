"""ClickUp UI items (7 Oct 2026): bulk uploads can be viewed/deleted, and the
notification bell lists real activity."""

import unittest
from unittest.mock import MagicMock

from fastapi import HTTPException

from app.api import call as call_api
from app.api import notifications
from app.services import bulk_upload_service as bulk


def _db(fetchone=None, fetchall=None):
    db = MagicMock()
    cur = db.cursor.return_value
    cur.fetchone.return_value = fetchone
    cur.fetchall.return_value = fetchall or []
    return db, cur


class BulkUploadTests(unittest.TestCase):
    def test_list_reports_progress_and_reference(self):
        db, cur = _db(fetchall=[{"upload_id": "u1", "filename": "leads.xlsx", "campaign_id": 3,
                                 "campaign_name": "Gen AI", "uploaded_at": "2026-10-07 10:00:00",
                                 "total_rows": 10, "completed": 4, "failed": 1, "cancelled": 0, "in_progress": 1}])
        [row] = bulk.list_uploads(db, tenant_id=9)
        self.assertEqual(row["sheet_url"], "upload:u1")
        self.assertEqual(row["pending"], 4)
        self.assertIn("bur.tenant_id=%s", cur.execute.call_args.args[0])

    def test_delete_removes_only_this_tenants_rows(self):
        db, cur = _db(fetchone={"total": 5, "active": 0})
        self.assertEqual(bulk.delete_upload(db, "u1", tenant_id=9), 5)
        sql, params = cur.execute.call_args.args
        self.assertTrue(sql.startswith("DELETE FROM bulk_upload_rows"))
        self.assertEqual(params, ("u1", 9))

    def test_delete_refused_while_a_call_is_live(self):
        db, _ = _db(fetchone={"total": 5, "active": 1})
        with self.assertRaises(HTTPException) as raised:
            call_api.delete_bulk_upload("u1", user={"tenant_id": 9}, db=db)
        self.assertEqual(raised.exception.status_code, 409)

    def test_delete_unknown_or_other_tenant_is_404(self):
        db, _ = _db(fetchone={"total": 0, "active": None})
        with self.assertRaises(HTTPException) as raised:
            call_api.delete_bulk_upload("nope", user={"tenant_id": 9}, db=db)
        self.assertEqual(raised.exception.status_code, 404)


class NotificationTests(unittest.TestCase):
    def test_events_are_labelled_and_linked(self):
        base = {"created_at": "2026-10-07 10:00:00", "duration": 120, "customer_name": "Ravi", "campaign_name": "Gen AI"}
        lead = notifications._event({**base, "id": 1, "st": "completed", "qualification": "hot", "call_direction": "outbound"})
        failed = notifications._event({**base, "id": 2, "st": "no-answer", "qualification": None, "call_direction": "outbound"})
        live = notifications._event({**base, "id": 3, "st": "in-progress", "qualification": None, "call_direction": "outbound"})
        self.assertEqual((lead["kind"], lead["link"]), ("lead", "/calls/1"))
        self.assertIn("no answer", failed["title"])
        self.assertIsNone(live)

    def test_query_is_tenant_scoped(self):
        db, cur = _db(fetchall=[])
        notifications.notifications(user={"tenant_id": 9}, db=db)
        sql, params = cur.execute.call_args.args
        self.assertIn("l.tenant_id=%s", sql)
        self.assertEqual(params, (9,))


if __name__ == "__main__":
    unittest.main()
