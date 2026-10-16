"""Paid dedicated-number slots: manual grants, Razorpay events, release of unpaid numbers, reminders."""
import unittest
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

from app.services import number_slot_service as slots


def _db(*rows):
    db = MagicMock()
    db.cursor.return_value.fetchone.side_effect = list(rows)
    return db


class GrantTests(unittest.TestCase):
    def test_new_manual_slot_is_paid_for_thirty_days_per_month(self):
        db = _db()
        db.cursor.return_value.lastrowid = 9
        out = slots.grant_manual(db, 12, months=2)
        self.assertEqual(9, out["slot_id"])
        self.assertAlmostEqual((out["paid_until"] - datetime.utcnow()).days, 59, delta=1)
        sql, params = db.cursor.return_value.execute.call_args.args
        self.assertIn("INSERT INTO number_slots", sql)
        self.assertEqual((12, out["paid_until"]), params)

    def test_renewing_extends_from_the_current_paid_until(self):
        future = datetime.utcnow() + timedelta(days=10)
        db = _db({"id": 5, "paid_until": future})
        out = slots.grant_manual(db, 12, months=1, slot_id=5)
        self.assertAlmostEqual((out["paid_until"] - future).days, 30, delta=1)

    def test_months_must_be_positive(self):
        with self.assertRaises(ValueError):
            slots.grant_manual(MagicMock(), 12, months=0)


class ReleaseTests(unittest.TestCase):
    def test_numbers_beyond_live_slots_are_released_newest_first(self):
        released = []
        with patch.object(slots, "numbers_held", return_value=[{"id": 3, "provisioned_number": "918000000003"},
                                                                {"id": 2, "provisioned_number": "918000000002"}]), \
                patch.object(slots, "live_slot_count", return_value=1), \
                patch("app.services.tenant_credentials_service.get_credential", return_value={"from_number": "+918000000003"}), \
                patch("app.services.tenant_credentials_service.set_credential") as set_cred:
            out = slots.release_excess_numbers(MagicMock(), 12, releaser=released.append)
        self.assertEqual(["918000000003"], out)
        self.assertEqual(["918000000003"], released)
        self.assertEqual("", set_cred.call_args.args[3]["from_number"])  # falls back to the shared number

    def test_nothing_is_released_while_slots_cover_the_numbers(self):
        releaser = MagicMock()
        with patch.object(slots, "numbers_held", return_value=[{"id": 2, "provisioned_number": "91800"}]), \
                patch.object(slots, "live_slot_count", return_value=1):
            self.assertEqual([], slots.release_excess_numbers(MagicMock(), 12, releaser=releaser))
        releaser.assert_not_called()

    def test_a_failed_release_is_kept_for_the_next_pass(self):
        def boom(number):
            raise RuntimeError("plivo down")
        with patch.object(slots, "numbers_held", return_value=[{"id": 2, "provisioned_number": "91800"}]), \
                patch.object(slots, "live_slot_count", return_value=0):
            self.assertEqual([], slots.release_excess_numbers(MagicMock(), 12, releaser=boom))


class RazorpayEventTests(unittest.TestCase):
    def test_unknown_subscription_is_not_a_number_slot(self):
        self.assertIsNone(slots.apply_razorpay_event(_db(None), {"id": "sub_x", "status": "active"}))

    def test_charged_subscription_becomes_active_until_period_end(self):
        db = _db({"id": 4, "tenant_id": 12})
        end = int((datetime.utcnow() + timedelta(days=30)).timestamp())
        self.assertEqual("active", slots.apply_razorpay_event(db, {"id": "sub_n", "status": "active", "current_end": end}))
        self.assertIn("status='active'", db.cursor.return_value.execute.call_args.args[0])

    def test_cancelled_subscription_ends_and_releases(self):
        db = _db({"id": 4, "tenant_id": 12})
        with patch.object(slots, "release_excess_numbers", return_value=["918"]) as release:
            self.assertEqual("ended", slots.apply_razorpay_event(db, {"id": "sub_n", "status": "cancelled"}))
        release.assert_called_once()


class UpkeepTests(unittest.TestCase):
    def test_reminds_before_lapse_and_releases_after(self):
        now = datetime.utcnow()
        db = MagicMock()
        cur = db.cursor.return_value
        cur.fetchall.side_effect = [
            [{"id": 1, "tenant_id": 12, "paid_until": now + timedelta(days=2)}],  # due for a reminder
            [{"email": "owner@example.com"}],                                     # admins of tenant 12
            [{"id": 2, "tenant_id": 13}],                                          # lapsed
        ]
        sent = []
        with patch.object(slots, "release_excess_numbers", return_value=["91813"]) as release:
            out = slots.run_daily_upkeep(db, sender=lambda to, subject, text: sent.append(to), releaser=lambda n: None)
        self.assertEqual(["owner@example.com"], sent)
        self.assertEqual({"reminded": 1, "ended": 1, "released": ["91813"]}, out)
        release.assert_called_once()


if __name__ == "__main__":
    unittest.main()
