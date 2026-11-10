import hashlib
import unittest
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch
from fastapi import HTTPException
from app.services import subscription_button_service as buttons

TOKEN = "test_reference"
ROW = {"id":1,"tenant_id":42,"product":"starter","expires_at":datetime.utcnow()+timedelta(minutes=10),"binding":None}

def db_with(*rows):
    db=MagicMock();db.cursor.return_value.fetchone.side_effect=rows
    db.cursor.return_value.lastrowid=9
    return db

def event(**changes):
    payment={"id":"pay_test","amount":176882,"currency":"INR","status":"captured","notes":{"voice_checkout_reference":TOKEN},**changes}
    return {"payload":{"payment":{"entity":payment}}}

class SubscriptionButtonTests(unittest.TestCase):
    def test_missing_reference_does_not_use_email_or_amount(self):
        db=MagicMock()
        self.assertIsNone(buttons.prepare_webhook(db,"payment.captured",event(notes={})))
        db.cursor.assert_not_called()

    def test_invalid_reference_cannot_grant(self):
        db=db_with(None)
        self.assertEqual("invalid_reference",buttons.prepare_webhook(db,"payment.captured",event()))
        self.assertFalse(any("INSERT" in x.args[0] for x in db.cursor.return_value.execute.call_args_list))

    def test_expired_unbound_reference_cannot_grant(self):
        db=db_with({**ROW,"expires_at":datetime.utcnow()-timedelta(seconds=1)})
        self.assertEqual("invalid_reference",buttons.prepare_webhook(db,"payment.captured",event()))

    def test_wrong_currency_or_amount_cannot_grant(self):
        for changes in ({"currency":"USD"},{"amount":1},{"status":"authorized"}):
            db=db_with(ROW, {"id":42})
            result=buttons.prepare_webhook(db,"payment.captured",event(**changes))
            self.assertIn(result,("invalid_payment","awaiting_payment"))
            self.assertFalse(any("INSERT" in x.args[0] for x in db.cursor.return_value.execute.call_args_list))

    def test_one_time_grants_only_bound_workspace_without_email_lookup(self):
        db=db_with(ROW,{"id":42},None)
        with patch.object(buttons.pages,"_grant_plan",return_value=datetime.utcnow()) as grant:
            self.assertEqual("applied",buttons.prepare_webhook(db,"payment.captured",event(email="different@example.invalid")))
        grant.assert_called_once_with(db,42,"starter")
        sql=" ".join(x.args[0] for x in db.cursor.return_value.execute.call_args_list)
        self.assertNotIn("app_users",sql)
        self.assertIn("UPDATE subscription_button_checkouts",sql)
        db.commit.assert_not_called()  # route owns atomic payment/binding/grant commit

    def test_same_reference_cannot_pay_twice_or_change_to_subscription(self):
        db=db_with({**ROW,"binding":"pay_old"},{"id":42})
        self.assertEqual("reference_already_used",buttons.prepare_webhook(db,"payment.captured",event()))

    def test_duplicate_payment_does_not_extend_access(self):
        db=db_with({**ROW,"binding":"pay_test"},{"id":42})
        self.assertEqual("duplicate",buttons.prepare_webhook(db,"payment.captured",event()))

    def test_subscription_charge_is_never_one_time_grant(self):
        db=db_with(ROW,{"id":42})
        self.assertEqual("awaiting_subscription_event",buttons.prepare_webhook(db,"payment.captured",event(invoice_id="inv_test")))

    def test_subscription_binding_validates_plan_and_injects_paid_gate(self):
        entity={"id":"sub_test","plan_id":buttons.renewal.PLANS["starter"][0],"status":"authenticated","notes":{"voice_checkout_reference":TOKEN}}
        db=db_with(None,ROW,{"id":42},None)
        self.assertIsNone(buttons.prepare_webhook(db,"subscription.authenticated",{"payload":{"subscription":{"entity":entity}}}))
        self.assertEqual("auto_renewal",entity["notes"]["billing_mode"])
        sql=" ".join(x.args[0] for x in db.cursor.return_value.execute.call_args_list)
        self.assertNotIn("UPDATE tenants",sql)
        self.assertIn("INSERT INTO subscriptions",sql)

    def test_reference_cannot_subscribe_to_different_product(self):
        entity={"id":"sub_test","plan_id":buttons.renewal.PLANS["pro"][0],"notes":{"voice_checkout_reference":TOKEN}}
        db=db_with(None,ROW,{"id":42})
        self.assertEqual("invalid_plan",buttons.prepare_webhook(db,"subscription.authenticated",{"payload":{"subscription":{"entity":entity}}}))

    def test_later_subscription_events_reuse_binding_after_reference_expiry(self):
        entity={"id":"sub_test","plan_id":buttons.renewal.PLANS["starter"][0],"notes":{}}
        db=db_with({**ROW,"binding":"sub_test","expires_at":datetime.utcnow()-timedelta(days=90)},{"id":42})
        self.assertIsNone(buttons.prepare_webhook(db,"subscription.charged",{"payload":{"subscription":{"entity":entity}}}))
        self.assertEqual("auto_renewal",entity["notes"]["billing_mode"])

    def test_prepaid_plan_cannot_be_charged_immediately(self):
        db=db_with({"subscription_status":"active","current_period_end":datetime.utcnow()+timedelta(days=5)},None)
        with patch.object(buttons.renewal,"available",return_value=True):
            with self.assertRaises(HTTPException):buttons.begin(db,{"tenant_id":42},"starter")
        db.commit.assert_not_called()

    def test_checkout_reference_is_random_hashed_and_scoped(self):
        db=db_with({"subscription_status":"trial","current_period_end":None},None)
        with patch.object(buttons.renewal,"available",return_value=True):data=buttons.begin(db,{"tenant_id":42},"starter")
        insert=db.cursor.return_value.execute.call_args.args[1]
        self.assertEqual(insert[0],hashlib.sha256(data["checkout_reference"].encode()).hexdigest())
        self.assertEqual(insert[1:3],(42,"starter"))
        self.assertEqual(data["button_id"],buttons.BUTTONS["starter"])

    def test_signed_route_binds_new_subscription_and_only_grants_a_paid_cycle(self):
        import asyncio, json, time
        from app.api import billing
        from test_billing_api import _FakeRequest
        for paid in (0,1):
            db=db_with(None,ROW,{"id":42},None,{"tenant_id":42,"plan_code":"starter"})
            entity={"id":"sub_test","plan_id":buttons.renewal.PLANS["starter"][0],"status":"active","paid_count":paid,
                    "current_start":int(time.time())-60,"current_end":int(time.time())+86400,
                    "notes":{"voice_checkout_reference":TOKEN}}
            raw=json.dumps({"event":"subscription.activated","payload":{"subscription":{"entity":entity}}}).encode()
            with patch.object(billing.razorpay_service,"verify_webhook_signature",return_value=True):
                asyncio.run(billing.razorpay_webhook(_FakeRequest(raw,{}),db))
            grants=[x for x in db.cursor.return_value.execute.call_args_list if "UPDATE tenants o" in x.args[0]]
            self.assertEqual(len(grants),paid)
            if paid:self.assertEqual(grants[0].args[1][-1],42)

    def test_delayed_signed_payment_uses_provider_creation_time_for_expiry(self):
        import time
        db=db_with({**ROW,"expires_at":datetime.utcnow()-timedelta(seconds=5)},{"id":42},None)
        with patch.object(buttons.pages,"_grant_plan",return_value=datetime.utcnow()):
            self.assertEqual("applied",buttons.prepare_webhook(db,"payment.captured",event(created_at=int(time.time())-60)))


# Payment entitlement tests isolate asynchronous notification delivery.
def setUpModule():
    global _notification_queue_patch
    _notification_queue_patch = patch("app.services.billing_notifications.safe_enqueue")
    _notification_queue_patch.start()

def tearDownModule():
    _notification_queue_patch.stop()
