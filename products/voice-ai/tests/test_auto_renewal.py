import unittest
from datetime import datetime,timedelta,timezone
from unittest.mock import MagicMock,patch
from fastapi import HTTPException
from app.services import auto_renewal_service as renewal, razorpay_service as provider, number_slot_service as slots
from app.api import billing

ADMIN={"tenant_id":12,"id":4,"email":"owner@example.com"}
def db_with(*rows):
    db=MagicMock();db.cursor.return_value.fetchone.side_effect=list(rows);return db

def org(**kw):
    return {"name":"Workspace","plan_code":"starter","subscription_status":"trialing","current_period_end":None,"razorpay_customer_id":"cust_existing",**kw}

class RenewalTests(unittest.TestCase):
    def setUp(self):
        self.available=patch.object(renewal,"available",return_value=True);self.available.start();self.addCleanup(self.available.stop)
        self.remote=patch.object(provider,"fetch_plan",return_value={"period":"monthly","interval":1,"item":{"currency":"INR","amount":176882}});self.fetch=self.remote.start();self.addCleanup(self.remote.stop)
        self.creator=patch.object(provider,"create_subscription",return_value={"id":"sub_new","status":"created"});self.create=self.creator.start();self.addCleanup(self.creator.stop)
        self.key=patch.object(provider,"key_id",return_value="rzp_live_public");self.key.start();self.addCleanup(self.key.stop)
    def test_trial_checkout_does_not_activate_workspace(self):
        db=db_with(org(),{"price_inr_paise":149900},None)
        r=renewal.begin(db,ADMIN,"starter")
        self.assertEqual(r["amount_paise"],176882)
        self.assertIsNone(self.create.call_args.kwargs["start_at"])
        self.assertEqual(self.create.call_args.kwargs["notes"]["tenant_id"],"12")
        sql=" ".join(c.args[0] for c in db.cursor.return_value.execute.call_args_list)
        self.assertNotIn("subscription_status='active'",sql)
        db.commit.assert_called_once()
    def test_prepaid_period_delays_first_charge_in_utc(self):
        end=datetime.utcnow()+timedelta(days=10)
        db=db_with(org(subscription_status="active",current_period_end=end),{"price_inr_paise":149900},None)
        r=renewal.begin(db,ADMIN,"starter")
        self.assertEqual(self.create.call_args.kwargs["start_at"],int(end.replace(tzinfo=timezone.utc).timestamp()))
        self.assertEqual(r["first_charge_at"],end.isoformat()+"Z")
    def test_paid_plan_switch_cannot_double_charge(self):
        db=db_with(org(subscription_status="active",plan_code="pro",current_period_end=datetime.utcnow()+timedelta(days=5)),{"price_inr_paise":149900},None)
        with self.assertRaises(HTTPException):renewal.begin(db,ADMIN,"starter")
        self.create.assert_not_called()
    def test_existing_pending_subscription_blocks_duplicates(self):
        db=db_with(org(),{"price_inr_paise":149900},{"id":9})
        with self.assertRaises(HTTPException):renewal.begin(db,ADMIN,"starter")
        self.create.assert_not_called()
    def test_unpaid_checkout_can_switch_plan_after_provider_cancellation(self):
        pending={"id":9,"status":"created","plan_code":"pro","razorpay_subscription_id":"sub_old"}
        db=db_with(org(),{"price_inr_paise":149900},pending)
        with patch.object(provider,"fetch_subscription",return_value={"status":"created","paid_count":0}),patch.object(provider,"cancel_subscription",return_value={"status":"cancelled","paid_count":0}) as cancel:
            renewal.begin(db,ADMIN,"starter")
        cancel.assert_called_once_with("sub_old",cancel_at_cycle_end=False)
        self.create.assert_called_once()
        self.assertIn("UPDATE subscriptions SET status='cancelled'", " ".join(c.args[0] for c in db.cursor.return_value.execute.call_args_list))

    def test_same_unpaid_plan_reuses_checkout(self):
        pending={"id":9,"status":"created","plan_code":"starter","razorpay_subscription_id":"sub_old"}
        db=db_with(org(),{"price_inr_paise":149900},pending)
        with patch.object(provider,"fetch_subscription",return_value={"status":"created","paid_count":0}),patch.object(provider,"cancel_subscription") as cancel:
            result=renewal.begin(db,ADMIN,"starter")
        self.assertEqual(result["razorpay_subscription_id"],"sub_old")
        self.create.assert_not_called();cancel.assert_not_called()

    def test_provider_authorised_or_paid_checkout_cannot_be_replaced(self):
        for remote in [{"status":"authenticated","paid_count":0},{"status":"active","paid_count":1},{"status":"created","paid_count":1}]:
            with self.subTest(remote=remote):
                db=db_with(org(),{"price_inr_paise":149900},{"id":9,"status":"created","plan_code":"pro","razorpay_subscription_id":"sub_old"})
                with patch.object(provider,"fetch_subscription",return_value=remote),patch.object(provider,"cancel_subscription") as cancel:
                    with self.assertRaises(HTTPException):renewal.begin(db,ADMIN,"starter")
                cancel.assert_not_called();self.create.assert_not_called()

    def test_failed_remote_cancellation_never_creates_second_subscription(self):
        db=db_with(org(),{"price_inr_paise":149900},{"id":9,"status":"created","plan_code":"pro","razorpay_subscription_id":"sub_old"})
        with patch.object(provider,"fetch_subscription",return_value={"status":"created","paid_count":0}),patch.object(provider,"cancel_subscription",return_value={"status":"active"}):
            with self.assertRaises(HTTPException):renewal.begin(db,ADMIN,"starter")
        self.create.assert_not_called()

    def test_provider_price_mismatch_creates_nothing(self):
        self.fetch.return_value={"period":"monthly","interval":1,"item":{"currency":"INR","amount":100}}
        db=db_with(org(),{"price_inr_paise":149900},None)
        with self.assertRaises(HTTPException):renewal.begin(db,ADMIN,"starter")
        self.create.assert_not_called()
    def test_wrong_number_slot_does_not_fall_back_to_another_tenant(self):
        db=db_with(org(),None)
        with self.assertRaises(HTTPException):renewal.begin(db,ADMIN,"phone_number",99)
        self.assertEqual(db.cursor.return_value.execute.call_args.args[1],(99,12))
        self.create.assert_not_called()
    def test_existing_number_keeps_its_slot_and_paid_time(self):
        end=datetime.utcnow()+timedelta(days=8)
        self.fetch.return_value={"period":"monthly","interval":1,"item":{"currency":"INR","amount":35282}}
        db=db_with(org(),{"id":5,"source":"manual","status":"active","paid_until":end,"razorpay_subscription_id":None})
        renewal.begin(db,ADMIN,"phone_number",5)
        sql=" ".join(c.args[0] for c in db.cursor.return_value.execute.call_args_list)
        self.assertNotIn("INSERT INTO number_slots",sql)
        self.assertEqual(self.create.call_args.kwargs["start_at"],int(end.replace(tzinfo=timezone.utc).timestamp()))
        self.assertIn("tenant_id=%s FOR UPDATE",sql)
    def test_cancel_before_first_charge_preserves_prepaid_slot(self):
        db=db_with({"id":12},{"id":5,"status":"active","razorpay_subscription_id":"sub_n"})
        with patch.object(provider,"fetch_subscription",return_value={"status":"authenticated"}),patch.object(provider,"cancel_subscription") as cancel:
            renewal.cancel(db,ADMIN,5)
        cancel.assert_called_once_with("sub_n",cancel_at_cycle_end=False)
        sql=" ".join(c.args[0] for c in db.cursor.return_value.execute.call_args_list)
        self.assertIn("source='manual'",sql);self.assertNotIn("release",sql)
    def test_sdk_scheduled_start_is_passed_without_upfront_addon(self):
        self.creator.stop()
        with patch.object(provider,"_client") as client:
            provider.create_subscription("plan_x","cust_x",start_at=2000000000)
        data=client.return_value.subscription.create.call_args.args[0]
        self.assertEqual(data["start_at"],2000000000);self.assertNotIn("addons",data)
    def test_authorisation_does_not_grant_number_access(self):
        db=db_with({"id":5,"tenant_id":12})
        slots.apply_razorpay_event(db,{"id":"sub_n","status":"authenticated"})
        self.assertEqual(db.cursor.return_value.execute.call_count,1)
    def test_cancellation_does_not_release_a_prepaid_number(self):
        db=db_with({"id":5,"tenant_id":12,"source":"manual","paid_until":datetime.utcnow()+timedelta(days=5)})
        with patch.object(slots,"release_excess_numbers") as release:
            slots.apply_razorpay_event(db,{"id":"sub_n","status":"cancelled"})
        release.assert_not_called()
    def test_api_rolls_back_on_provider_error(self):
        db=MagicMock()
        with patch.object(renewal,"begin",side_effect=RuntimeError("private provider detail")):
            with self.assertRaises(HTTPException) as error:billing.start_auto_renewal(billing.AutoRenewalIn(product="starter"),ADMIN,db)
        self.assertNotIn("private",error.exception.detail);db.rollback.assert_called_once()


class RecurringWebhookTests(unittest.TestCase):
    def test_unpaid_active_event_does_not_grant_plan(self):
        import asyncio,json
        from test_billing_api import _FakeRequest
        db=db_with({"tenant_id":12,"plan_code":"starter"})
        raw=json.dumps({"event":"subscription.activated","payload":{"subscription":{"entity":{
            "id":"sub_new","status":"active","paid_count":0,"notes":{"billing_mode":"auto_renewal"}}}}}).encode()
        with patch.object(provider,"verify_webhook_signature",return_value=True),patch.object(billing.payment_page_service,"handle_webhook",return_value=None):
            asyncio.run(billing.razorpay_webhook(_FakeRequest(raw,{}),db))
        sql=" ".join(c.args[0] for c in db.cursor.return_value.execute.call_args_list)
        self.assertNotIn("UPDATE tenants",sql)
    def test_prepaid_access_is_protected_from_cancellation_event(self):
        import asyncio,json
        from test_billing_api import _FakeRequest
        db=db_with({"tenant_id":12,"plan_code":"starter"})
        raw=json.dumps({"event":"subscription.cancelled","payload":{"subscription":{"entity":{
            "id":"sub_new","status":"cancelled","notes":{"billing_mode":"auto_renewal"}}}}}).encode()
        with patch.object(provider,"verify_webhook_signature",return_value=True),patch.object(billing.payment_page_service,"handle_webhook",return_value=None):
            asyncio.run(billing.razorpay_webhook(_FakeRequest(raw,{}),db))
        statements=[c.args[0] for c in db.cursor.return_value.execute.call_args_list if "UPDATE tenants" in c.args[0]]
        self.assertEqual(len(statements),1)
        self.assertIn("current_period_end<=UTC_TIMESTAMP()",statements[0])


class RolloutGateTests(unittest.TestCase):
    def test_live_keys_do_not_enable_auto_renewal_without_explicit_gate(self):
        with patch.dict("os.environ",{"RAZORPAY_KEY_ID":"rzp_live_public","RAZORPAY_KEY_SECRET":"test-secret","RAZORPAY_WEBHOOK_SECRET":"test-webhook","BILLING_AUTO_RENEWAL_ENABLED":"0"}):
            self.assertFalse(renewal.available())
    def test_halted_prepaid_number_retains_provider_correlation(self):
        db=db_with({"id":5,"tenant_id":12,"source":"razorpay","paid_until":datetime.utcnow()+timedelta(days=5)})
        self.assertEqual(slots.apply_razorpay_event(db,{"id":"sub_n","status":"halted"}),"halted")
        self.assertEqual(db.cursor.return_value.execute.call_count,1)


class ResumeTests(unittest.TestCase):
    def test_resume_uses_existing_subscription_without_creating_or_charging(self):
        db=db_with({"razorpay_subscription_id":"sub_existing"})
        with patch.object(provider,"fetch_subscription",return_value={"status":"created","paid_count":0,"short_url":"https://rzp.io/rzp/test-authorisation"}) as fetch,patch.object(provider,"create_subscription") as create:
            result=renewal.resume(db,ADMIN)
        fetch.assert_called_once_with("sub_existing");create.assert_not_called()
        self.assertEqual(result["url"],"https://rzp.io/rzp/test-authorisation")
        self.assertEqual(db.cursor.return_value.execute.call_args.args[1],(12,))
        db.commit.assert_not_called()
    def test_other_workspace_number_is_not_resumed(self):
        db=db_with(None)
        with patch.object(provider,"fetch_subscription") as fetch:
            with self.assertRaises(HTTPException):renewal.resume(db,ADMIN,99)
        self.assertEqual(db.cursor.return_value.execute.call_args.args[1],(99,12));fetch.assert_not_called()
    def test_completed_authorisation_is_not_reopened(self):
        db=db_with({"razorpay_subscription_id":"sub_existing"})
        with patch.object(provider,"fetch_subscription",return_value={"status":"active","paid_count":1}):
            with self.assertRaises(HTTPException) as error:renewal.resume(db,ADMIN)
        self.assertEqual(error.exception.status_code,409)
    def test_untrusted_provider_redirect_is_rejected(self):
        for url in ["http://rzp.io/test","https://rzp.io.evil.example/test","https://evil.example/test","https://user:password@rzp.io/test"]:
            with self.subTest(url=url),patch.object(provider,"fetch_subscription",return_value={"status":"created","paid_count":0,"short_url":url}):
                with self.assertRaises(HTTPException):renewal.resume(db_with({"razorpay_subscription_id":"sub_existing"}),ADMIN)


# Payment entitlement tests isolate asynchronous notification delivery.
def setUpModule():
    global _notification_queue_patch
    _notification_queue_patch = patch("app.services.billing_notifications.safe_enqueue")
    _notification_queue_patch.start()

def tearDownModule():
    _notification_queue_patch.stop()
