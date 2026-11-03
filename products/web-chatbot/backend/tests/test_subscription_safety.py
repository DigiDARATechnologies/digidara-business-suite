import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from models import Tenant
import subscription_service as svc

class SubscriptionSafetyTests(unittest.TestCase):
    def setUp(self):
        self.tenant=SimpleNamespace(id="a",razorpay_subscription_id="sub_a",subscription_status="created",current_period_end=None)
        self.plan=SimpleNamespace(razorpay_plan_id="plan_pro",amount_paise=149900)
        self.db=Mock();self.db.scalar.return_value=self.tenant
        self.db.get.side_effect=lambda cls,key:self.tenant if cls is Tenant else self.plan
        self.event={"event":"subscription.charged","payload":{
            "subscription":{"entity":{"id":"sub_a","plan_id":"plan_pro","status":"active","current_end":1900000000,"notes":{"product":"automation","tenant_id":"a","plan_code":"pro"}}},
            "payment":{"entity":{"id":"pay_a","status":"captured","amount":149900,"currency":"INR"}}}}

    def test_reopening_reuses_mandate(self):
        response=Mock();response.json.return_value={"id":"sub_a","plan_id":"plan_pro","status":"created","notes":{"platforms":"[\"website\",\"whatsapp\"]"}}
        with patch.object(svc,"_keys",return_value=("test","test")),patch.object(svc.httpx,"get",return_value=response),patch.object(svc.httpx,"post") as post:
            self.assertEqual(svc.start_subscription(self.db,self.tenant,"pro",["website","whatsapp"]),"sub_a")
            post.assert_not_called()

    def test_invalid_payment_does_not_activate(self):
        payment=self.event["payload"]["payment"]["entity"]
        for key,value in [("amount",1),("currency","USD"),("status","authorized")]:
            old=payment[key];payment[key]=value
            self.assertEqual(svc.handle_event(self.db,self.event),"invalid_payment")
            self.db.add.assert_not_called();self.db.commit.assert_not_called()
            payment[key]=old

    def test_foreign_subscription_does_not_activate(self):
        self.event["payload"]["subscription"]["entity"]["id"]="other"
        self.assertEqual(svc.handle_event(self.db,self.event),"unmatched")
        self.db.commit.assert_not_called()

    def test_cancellation_schedules_only_paid_active_subscription(self):
        with patch.object(svc,"_keys",return_value=("test","test")),patch.object(svc.httpx,"post") as post:
            svc.cancel_subscription(self.tenant)
            self.assertEqual(post.call_args.kwargs["json"],{"cancel_at_cycle_end":0})
            self.tenant.subscription_status="active"
            svc.cancel_subscription(self.tenant)
            self.assertEqual(post.call_args.kwargs["json"],{"cancel_at_cycle_end":1})
