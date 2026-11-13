"""13 Nov 2026: optional customer GSTIN, printed on Razorpay invoices."""

import unittest
from unittest.mock import MagicMock, patch

from fastapi import HTTPException

from app.services import gst_details_service as gst


class GstinValidationTests(unittest.TestCase):
    def test_real_gstin_passes_and_is_normalised(self):
        self.assertEqual(gst.normalize_gstin(" 33aalcd2580n1zb "), "33AALCD2580N1ZB")

    def test_blank_means_no_gstin(self):
        self.assertIsNone(gst.normalize_gstin(""))
        self.assertIsNone(gst.normalize_gstin(None))

    def test_bad_checksum_or_format_rejected(self):
        for bad in ("33AALCD2580N1ZC", "33AALCD2580N1Z", "ABCDEFGHIJKLMNO", "99AALCD2580N1ZB"):
            with self.assertRaises(HTTPException, msg=bad):
                gst.normalize_gstin(bad)


class SaveTests(unittest.TestCase):
    def _db(self, customer_id=None):
        db = MagicMock()
        cursor = db.cursor.return_value
        cursor.fetchone.side_effect = [
            {"razorpay_customer_id": customer_id},
            {"billing_gstin": "33AALCD2580N1ZB", "billing_legal_name": "Acme"},
        ]
        return db, cursor

    def test_gstin_needs_business_name(self):
        db, _ = self._db()
        with self.assertRaises(HTTPException):
            gst.save(db, 5, "33AALCD2580N1ZB", "")

    def test_saved_and_synced_to_existing_razorpay_customer(self):
        db, cursor = self._db("cust_1")
        with patch.object(gst, "sync_customer") as sync:
            result = gst.save(db, 5, "33aalcd2580n1zb", "Acme")
        sql, params = cursor.execute.call_args_list[0][0]
        self.assertIn("%s", sql)
        self.assertEqual(params, ("33AALCD2580N1ZB", "Acme", 5))
        sync.assert_called_once_with("cust_1", "33AALCD2580N1ZB", "Acme")
        self.assertEqual(result["gstin"], "33AALCD2580N1ZB")

    def test_razorpay_failure_never_blocks(self):
        with patch("app.services.razorpay_service.edit_customer", side_effect=RuntimeError("down")):
            gst.sync_customer("cust_1", "33AALCD2580N1ZB", "Acme")


class CheckoutUsesGstinTests(unittest.TestCase):
    def test_new_customer_created_with_gstin(self):
        import inspect
        from app.services import auto_renewal_service
        src = inspect.getsource(auto_renewal_service.begin)
        self.assertIn("billing_gstin", src)
        self.assertIn("gstin=gstin", src)
        self.assertIn("sync_customer(customer_id, gstin", src)


if __name__ == "__main__":
    unittest.main()


class SubscriptionButtonGstinTests(unittest.TestCase):
    def test_every_plan_has_a_button_with_its_razorpay_plan(self):
        from app.services import auto_renewal_service as renewal
        from app.services import subscription_button_service as sb
        self.assertEqual(set(sb.BUTTONS), set(renewal.PLANS))
        self.assertTrue(all(renewal.PLANS[p][0] for p in sb.BUTTONS))

    def test_gstin_read_from_button_notes(self):
        from app.services.subscription_button_service import gstin_from_notes
        self.assertEqual(gstin_from_notes({"notes": {"GSTIN": " 33aalcd2580n1zb"}}), "33AALCD2580N1ZB")
        self.assertEqual(gstin_from_notes({}, {"notes": {"gstin": "33AALCD2580N1ZB"}}), "33AALCD2580N1ZB")

    def test_blank_or_invalid_gstin_never_blocks(self):
        from app.services.subscription_button_service import gstin_from_notes
        self.assertIsNone(gstin_from_notes({"notes": {"gstin": ""}}))
        self.assertIsNone(gstin_from_notes({"notes": {"gstin": "not-a-gstin"}}))
        self.assertIsNone(gstin_from_notes({"notes": {"voice_checkout_reference": "x"}}))

    def test_saved_and_synced_to_payment_customer(self):
        from app.services import subscription_button_service as sb
        db = MagicMock()
        db.cursor.return_value.fetchone.return_value = {"billing_legal_name": None, "razorpay_customer_id": "cust_old"}
        with patch("app.services.gst_details_service.sync_customer") as sync:
            sb.save_gstin_from_checkout(db, 7, "33AALCD2580N1ZB", {"customer_id": "cust_new"})
        sync.assert_called_once_with("cust_new", "33AALCD2580N1ZB", None)


class StaleCheckoutTests(unittest.TestCase):
    def test_unpaid_created_checkout_is_cancelled(self):
        from app.services import subscription_button_service as sb
        prov = MagicMock()
        prov.fetch_subscription.return_value = {"status": "created", "paid_count": 0}
        prov.cancel_subscription.return_value = {"status": "cancelled", "paid_count": 0}
        with patch.object(sb.renewal, "provider", prov):
            self.assertTrue(sb.cancel_unpaid_checkout("sub_1"))
        prov.cancel_subscription.assert_called_once_with("sub_1", cancel_at_cycle_end=False)

    def test_paid_or_active_is_never_cancelled(self):
        from app.services import subscription_button_service as sb
        for remote in ({"status": "active", "paid_count": 1}, {"status": "created", "paid_count": 1},
                       {"status": "authenticated", "paid_count": 0}):
            prov = MagicMock()
            prov.fetch_subscription.return_value = remote
            with patch.object(sb.renewal, "provider", prov):
                self.assertFalse(sb.cancel_unpaid_checkout("sub_1"), remote)
            prov.cancel_subscription.assert_not_called()


class ButtonCheckoutMatchTests(unittest.TestCase):
    """13 Nov 2026: Razorpay's button form dropped the hidden reference, so
    Gia's Workspace's Starter + number payments were never applied."""

    ENTITY = {"id": "sub_x", "plan_id": "plan_Tyn3wWPDaYNz3Y", "source": "subscription_button",
              "customer_email": "GiaHolidays@gmail.com", "created_at": 1794577359,
              "notes": {"email": "giaholidays@gmail.com", "gstin": "33AANPE1776A1Z4"}}

    def test_binds_single_recent_checkout_of_payers_workspace(self):
        from app.services import subscription_button_service as sb
        c = MagicMock()
        c.fetchall.return_value = [{"id": 11, "tenant_id": 54, "product": "starter"}]
        self.assertEqual(sb.match_button_checkout(c, self.ENTITY)["tenant_id"], 54)
        sql, params = c.execute.call_args[0]
        self.assertIn("app_users", sql)
        self.assertEqual(params[0], "starter")
        self.assertEqual(params[-1], "giaholidays@gmail.com")

    def test_ambiguous_or_missing_match_binds_nothing(self):
        from app.services import subscription_button_service as sb
        c = MagicMock()
        c.fetchall.return_value = [{"id": 1, "tenant_id": 1}, {"id": 2, "tenant_id": 2}]
        self.assertIsNone(sb.match_button_checkout(c, self.ENTITY))
        c.fetchall.return_value = []
        self.assertIsNone(sb.match_button_checkout(c, self.ENTITY))
        self.assertIsNone(sb.match_button_checkout(c, {**self.ENTITY, "plan_id": "plan_unknown"}))
