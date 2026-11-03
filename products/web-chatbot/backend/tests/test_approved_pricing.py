import unittest
from datetime import datetime, timedelta
from unittest.mock import MagicMock
from fastapi import HTTPException
from models import Tenant
from plan_service import plan_for, channel_policy, check_channel
from billing_service import token_allowance

class ApprovedPricingTests(unittest.TestCase):
    def test_social_excludes_website_and_flex_counts_it(self):
        t=Tenant(id="one",name="One",plan="social",subscription_status="active",extra_channel_slots=0)
        self.assertNotIn("website", channel_policy(t)["allowed"])
        db=MagicMock();db.get.return_value=t
        with self.assertRaises(HTTPException): check_channel(db,"one","website")
        t.plan="flex"
        self.assertIn("website",channel_policy(t)["allowed"])
        self.assertEqual(channel_policy(t)["limit"],3)

    def test_paid_snapshot_retains_previous_limits(self):
        t=Tenant(id="one",name="One",plan="starter",subscription_status="active",extra_channel_slots=0)
        t.pricing_snapshot={"code":"starter","documents":20,"tokens":3000000,"social_channels":1}
        self.assertEqual(plan_for(t)["documents"],20)
        self.assertEqual(channel_policy(t)["limit"],2)
        t.pricing_snapshot=None
        self.assertEqual(plan_for(t)["documents"],5)
        self.assertEqual(channel_policy(t)["limit"],1)

    def test_unpaid_or_other_plan_snapshot_is_ignored(self):
        t=Tenant(id="one",name="One",plan="starter",subscription_status="active",extra_channel_slots=0)
        t.pricing_snapshot={"code":"premium","documents":None,"tokens":99000000}
        self.assertEqual(token_allowance(t),3000000)
        self.assertEqual(plan_for(t)["documents"],5)


    def test_platform_selection_scopes_changes_and_rejects_excess(self):
        from types import SimpleNamespace
        from routers.billing import PlatformSelection, select_platforms
        t=Tenant(id="one",name="One",plan="flex",subscription_status="active",extra_channel_slots=0)
        db=MagicMock();db.scalar.return_value=t
        user=SimpleNamespace(role="owner",tenant_id="one")
        select_platforms(PlatformSelection(channels=["website","whatsapp","instagram"]), user, db)
        self.assertEqual(t.enabled_channels,["website","whatsapp","instagram"])
        self.assertIn("tenants.id",str(db.scalar.call_args.args[0]))
        with self.assertRaises(HTTPException):
            select_platforms(PlatformSelection(channels=["website","whatsapp","instagram","messenger"]),user,db)
        user.role="member"
        with self.assertRaises(HTTPException):
            select_platforms(PlatformSelection(channels=[]),user,db)

    def test_only_next_paid_cycle_clears_previous_entitlements(self):
        import subscription_service as service
        from models import RazorpayPlan
        from types import SimpleNamespace
        start=datetime(2026,11,30)
        t=Tenant(id="one",name="One",plan="pro",subscription_status="active",razorpay_subscription_id="sub_one",current_period_end=start)
        t.pricing_snapshot={"code":"pro","documents":100,"paid_until":start.isoformat()}
        row=RazorpayPlan(code="pro",amount_paise=149900,razorpay_plan_id="plan_pro")
        db=MagicMock();db.get.side_effect=lambda cls,key:t if cls is Tenant else row
        payload={"event":"subscription.charged","payload":{"subscription":{"entity":{"id":"sub_one","plan_id":"plan_pro","status":"active","current_start":int(start.replace(tzinfo=__import__('datetime').timezone.utc).timestamp()),"current_end":int((start+timedelta(days=30)).replace(tzinfo=__import__('datetime').timezone.utc).timestamp()),"notes":{"product":"automation","tenant_id":"one","plan_code":"pro"}}},"payment":{"entity":{"id":"pay_one","status":"captured","currency":"INR","amount":149900}}}}
        self.assertEqual(service.handle_event(db,payload),"credited")
        self.assertIsNone(t.pricing_snapshot)
        self.assertEqual(plan_for(t)["documents"],10)


    def test_selected_platform_can_be_configured_without_deleting_old_agents(self):
        t=Tenant(id="one",name="One",plan="starter",subscription_status="active",extra_channel_slots=0,enabled_channels=["whatsapp"])
        db=MagicMock();db.get.return_value=t;db.scalar.return_value=4
        check_channel(db,"one","whatsapp")
        with self.assertRaises(HTTPException): check_channel(db,"one","website")
