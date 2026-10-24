"""Razorpay Payment Pages: matching a webhook payment to a product and workspace, applying it once."""
import unittest
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

from app.api import billing
from app.services import payment_page_service as pages


def _event(amount=176882, page_id="pl_TrF8vpSRtoL1Hl", email="Owner@Acme.in", status="captured", **payment):
    entity = {"id": "pay_1", "amount": amount, "status": status, "email": email, "contact": "+919800000000",
              "order_id": "order_1", "notes": {"email": email}, **payment}
    body = {"payment": {"entity": entity}}
    if page_id:
        body["order"] = {"entity": {"id": "order_1", "notes": {"payment_page_id": page_id}}}
    return {"event": "payment.captured", "payload": body}


def _db(*rows):
    db = MagicMock()
    db.cursor.return_value.fetchone.side_effect = list(rows)
    db.cursor.return_value.fetchall.return_value = []
    db.cursor.return_value.lastrowid = 7
    return db


class ProductMatchTests(unittest.TestCase):
    def test_page_id_anywhere_in_the_event_picks_the_product(self):
        self.assertEqual("pro", pages._product_for(_event(page_id="pl_TrFQ4lJzEU3jbm"), {"amount": 1}))

    def test_amount_alone_never_identifies_a_payment_from_shared_merchant(self):
        event = _event(amount=1533882, page_id=None)
        self.assertIsNone(pages._product_for(event, event["payload"]["payment"]["entity"]))

    def test_subscription_charges_never_match_by_amount(self):
        payment = {"amount": 35282, "invoice_id": "inv_1"}
        self.assertIsNone(pages._product_for({"payload": {}}, payment))

    def test_unknown_amount_is_not_a_page_payment(self):
        self.assertIsNone(pages._product_for({"payload": {}}, {"amount": 90000}))


class WebhookTests(unittest.TestCase):
    def test_other_events_are_ignored(self):
        self.assertIsNone(pages.handle_webhook(MagicMock(), "subscription.charged", _event()))

    def test_uncaptured_payment_is_ignored(self):
        self.assertIsNone(pages.handle_webhook(MagicMock(), "payment.captured", _event(status="authorized")))

    def test_minute_pack_orders_are_left_to_the_order_flow(self):
        db = _db({"1": 1})
        self.assertIsNone(pages.handle_webhook(db, "payment.captured", _event()))

    def test_same_payment_is_applied_once(self):
        db = _db(None, {"id": 3})
        self.assertEqual("duplicate", pages.handle_webhook(db, "order.paid", _event()))

    def test_payment_is_matched_by_recent_intent_and_applied(self):
        db = _db(None, None, {"tenant_id": 12})
        with patch.object(pages, "apply_payment") as apply:
            self.assertEqual("applied", pages.handle_webhook(db, "payment.captured", _event()))
        apply.assert_called_once_with(db, 7, 12)
        insert = [c for c in db.cursor.return_value.execute.call_args_list if "INSERT INTO payment_page_payments" in c.args[0]]
        self.assertEqual(("pay_1", "starter", 176882, "owner@acme.in", "+919800000000", 12), insert[0].args[1])

    def test_email_in_several_workspaces_stays_unmatched(self):
        db = _db(None, None, None)
        db.cursor.return_value.fetchall.return_value = [{"tenant_id": 1}, {"tenant_id": 2}]
        with patch.object(pages, "apply_payment") as apply:
            self.assertEqual("unmatched", pages.handle_webhook(db, "payment.captured", _event()))
        apply.assert_not_called()

    def test_single_workspace_with_that_email_is_used_without_intent(self):
        db = _db(None)
        db.cursor.return_value.fetchall.return_value = [{"tenant_id": 5}]
        self.assertEqual(5, pages._tenant_for(db, "owner@acme.in", "pro"))


class GrantTests(unittest.TestCase):
    def test_new_plan_starts_a_thirty_day_period_now(self):
        db = _db({"plan_code": "trial", "current_period_end": None})
        end = pages._grant_plan(db, 12, "pro")
        self.assertAlmostEqual((end - datetime.utcnow()).days, 29, delta=1)
        sql, params = db.cursor.return_value.execute.call_args.args
        self.assertIn("subscription_status='active'", sql)
        self.assertEqual(("pro", "pro"), params[:2])
        self.assertIsNotNone(params[2])  # period starts now

    def test_early_renewal_of_same_plan_extends_the_period(self):
        current_end = datetime.utcnow() + timedelta(days=5)
        db = _db({"plan_code": "pro", "current_period_end": current_end})
        end = pages._grant_plan(db, 12, "pro")
        self.assertEqual(current_end + timedelta(days=30), end)
        self.assertIsNone(db.cursor.return_value.execute.call_args.args[1][2])  # start unchanged

    def test_number_payment_renews_a_slot_about_to_lapse(self):
        db = _db({"id": 4})
        with patch("app.services.number_slot_service.grant_manual", return_value={"paid_until": datetime(2026, 12, 1)}) as grant:
            pages._grant_number(db, 12)
        grant.assert_called_once_with(db, 12, months=1, slot_id=4)

    def test_number_payment_adds_a_slot_when_none_is_lapsing(self):
        db = _db(None)
        with patch("app.services.number_slot_service.grant_manual", return_value={"paid_until": datetime(2026, 12, 1)}) as grant:
            pages._grant_number(db, 12)
        grant.assert_called_once_with(db, 12, months=1, slot_id=None)

    def test_applied_payment_cannot_be_applied_again(self):
        with self.assertRaises(ValueError):
            pages.apply_payment(_db({"product": "pro", "status": "applied"}), 7, 12)


class ApiTests(unittest.TestCase):
    def test_payment_page_url_records_intent_and_prefills_email(self):
        db = MagicMock()
        db.cursor.return_value.fetchone.return_value = None  # no recurring checkout
        out = billing.open_payment_page(billing.PaymentPageIn(product="premium"),
                                        admin={"tenant_id": 12, "id": 3, "email": "a@b.in"}, db=db)
        self.assertEqual("https://pages.razorpay.com/pl_TrFYQtgZBmGupE/view?email=a%40b.in", out["url"])
        params = db.cursor.return_value.execute.call_args.args[1]
        self.assertEqual((12, 3, "a@b.in", "premium"), params)

    def test_unknown_product_is_rejected(self):
        with self.assertRaises(billing.HTTPException):
            billing.open_payment_page(billing.PaymentPageIn(product="gold"),
                                      admin={"tenant_id": 12, "id": 3, "email": "a@b.in"}, db=MagicMock())


if __name__ == "__main__":
    unittest.main()
