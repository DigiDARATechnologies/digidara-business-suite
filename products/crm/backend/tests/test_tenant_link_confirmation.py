"""Linking a Voice AI / Chatbot tenant to a CRM tenant by owner email.

Regression for a QA finding (2026-09-24): a lead from a product tenant with no
mapping row was routed to the legacy CRM tenant, so with more than one CRM
customer every unmapped customer's leads leaked into tenant 1. Now the source's
owner email is matched to a CRM admin, the CRM tenant's admin must approve the
link, and until then the lead is held (HTTP 409, which the sender retries).
"""
import hashlib
import hmac
import json
import os
import time
import unittest

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-tenant-link-secret"
os.environ["JWT_SECRET_KEY"] = "test-tenant-link-jwt-secret-0123456789"
# Same reason as tests/test_tenant_isolation.py: Config is read once per process.
os.environ["CRM_INTEGRATION_API_KEY"] = "test-integration-key"
os.environ["CRM_INTEGRATION_SIGNING_SECRET"] = "test-integration-secret"

from flask_jwt_extended import create_access_token

from app import create_app
from extensions import db
from models import Lead, Notification, Tenant, TenantSyncSource, User


class TenantLinkConfirmationTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(
            TESTING=True,
            CRM_INTEGRATION_API_KEY="test-integration-key",
            CRM_INTEGRATION_SIGNING_SECRET="test-integration-secret",
        )
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        db.session.add_all([
            Tenant(id=1, name="Tenant A", slug="tenant-a", status="active"),
            Tenant(id=2, name="Tenant B", slug="tenant-b", status="active"),
        ])
        db.session.flush()
        self.admin_a = self.add_user(1, "owner@a.example", "admin")
        self.admin_b = self.add_user(2, "owner@b.example", "admin")
        self.staff_b = self.add_user(2, "staff@b.example", "staff")
        self.client = self.app.test_client()
        self.headers = {
            name: {"Authorization": f"Bearer {create_access_token(identity=str(user.id))}"}
            for name, user in (("admin_a", self.admin_a), ("admin_b", self.admin_b), ("staff_b", self.staff_b))
        }

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def add_user(self, tenant_id, email, role):
        user = User(name=email, email=email, login_id=email, role=role, is_active=1, tenant_id=tenant_id, otp_enabled=0)
        user.set_password("Password@123")
        db.session.add(user)
        db.session.commit()
        return user

    def post_lead(self, phone, source_tenant_id="voice-99", owner_email=None, source_system="voice_ai"):
        payload = {"source_system": source_system, "phone": phone, "name": "Caller"}
        if source_tenant_id is not None:
            payload["tenant_id"] = source_tenant_id
        if owner_email is not None:
            payload["tenant_owner_email"] = owner_email
        body = json.dumps(payload).encode()
        timestamp = str(int(time.time()))
        signature = hmac.new(b"test-integration-secret", f"{timestamp}.".encode() + body, hashlib.sha256).hexdigest()
        return self.client.post(
            "/api/integrations/leads", data=body, content_type="application/json",
            headers={"X-CRM-API-Key": "test-integration-key", "X-CRM-Timestamp": timestamp, "X-CRM-Signature": signature},
        )

    def link(self):
        return TenantSyncSource.query.filter_by(source_system="voice_ai", source_tenant_id="voice-99").first()

    # -- discovery ---------------------------------------------------------

    def test_matching_owner_email_creates_a_pending_link_and_holds_the_lead(self):
        response = self.post_lead("9000000001", owner_email="Owner@B.example")  # also proves case-insensitive
        self.assertEqual(409, response.status_code)  # not 2xx: the sender must keep retrying
        self.assertEqual("tenant_link_pending", response.get_json()["code"])
        self.assertIsNone(Lead.query.filter_by(phone="9000000001").first(), "nothing is stored while pending")
        link = self.link()
        self.assertEqual((2, "pending", "owner@b.example"), (link.crm_tenant_id, link.status, link.owner_email))

    def test_admins_of_the_matched_tenant_are_asked_to_approve(self):
        self.post_lead("9000000001", owner_email="owner@b.example")
        notes = Notification.query.filter_by(type="integration_link").all()
        self.assertEqual([self.admin_b.id], [note.user_id for note in notes])
        self.assertEqual({2}, {note.tenant_id for note in notes})

    def test_repeated_sync_does_not_pile_up_links_or_notifications(self):
        for phone in ("9000000001", "9000000002", "9000000003"):
            self.assertEqual(409, self.post_lead(phone, owner_email="owner@b.example").status_code)
        self.assertEqual(1, TenantSyncSource.query.filter_by(source_tenant_id="voice-99").count())
        self.assertEqual(1, Notification.query.filter_by(type="integration_link").count())

    def test_unknown_or_missing_email_never_routes_and_creates_no_link(self):
        for email in ("nobody@example.com", None):
            response = self.post_lead("9000000004", owner_email=email)
            self.assertEqual(409, response.status_code)
            self.assertEqual("tenant_link_unmatched", response.get_json()["code"])
        self.assertIsNone(self.link())
        self.assertIsNone(Lead.query.filter_by(phone="9000000004").first())

    def test_an_email_that_belongs_only_to_staff_does_not_match(self):
        response = self.post_lead("9000000005", owner_email="staff@b.example")
        self.assertEqual("tenant_link_unmatched", response.get_json()["code"])
        self.assertIsNone(self.link())

    def test_an_email_that_is_admin_in_two_tenants_is_ambiguous(self):
        self.add_user(1, "owner@b.example", "admin")  # same address, other tenant
        response = self.post_lead("9000000006", owner_email="owner@b.example")
        self.assertEqual("tenant_link_ambiguous", response.get_json()["code"])
        self.assertIsNone(self.link())

    def test_lead_without_a_source_tenant_is_not_guessed_into_tenant_1(self):
        response = self.post_lead("9000000007", source_tenant_id=None, owner_email="owner@a.example")
        self.assertEqual("tenant_unresolved", response.get_json()["code"])
        self.assertIsNone(Lead.query.filter_by(phone="9000000007").first())

    # -- approval ----------------------------------------------------------

    def test_after_the_admin_approves_leads_flow_into_that_tenant_only(self):
        self.post_lead("9000000008", owner_email="owner@b.example")
        link_id = self.link().id

        approved = self.client.post(f"/api/settings/connections/{link_id}/approve", headers=self.headers["admin_b"])
        self.assertEqual(200, approved.status_code)
        self.assertEqual("active", approved.get_json()["status"])
        self.assertEqual(self.admin_b.id, approved.get_json()["confirmed_by"])

        delivered = self.post_lead("9000000008", owner_email="owner@b.example")
        self.assertEqual(201, delivered.status_code)
        self.assertEqual(2, Lead.query.filter_by(phone="9000000008").one().tenant_id)

    def test_only_an_admin_of_the_matched_tenant_can_approve(self):
        self.post_lead("9000000009", owner_email="owner@b.example")
        link_id = self.link().id
        wrong_tenant = self.client.post(f"/api/settings/connections/{link_id}/approve", headers=self.headers["admin_a"])
        not_admin = self.client.post(f"/api/settings/connections/{link_id}/approve", headers=self.headers["staff_b"])
        self.assertEqual(404, wrong_tenant.status_code, "another tenant must not even learn the link exists")
        self.assertEqual(403, not_admin.status_code)
        self.assertEqual("pending", self.link().status)

    def test_rejected_link_keeps_holding_leads_and_is_never_rerouted(self):
        self.post_lead("9000000010", owner_email="owner@b.example")
        link_id = self.link().id
        self.client.post(f"/api/settings/connections/{link_id}/reject", headers=self.headers["admin_b"])
        response = self.post_lead("9000000010", owner_email="owner@b.example")
        self.assertEqual(409, response.status_code)
        self.assertEqual("tenant_link_rejected", response.get_json()["code"])
        self.assertIsNone(Lead.query.filter_by(phone="9000000010").first())

    def test_connections_list_only_shows_this_tenants_links(self):
        self.post_lead("9000000011", owner_email="owner@b.example")
        mine = self.client.get("/api/settings/connections", headers=self.headers["admin_b"]).get_json()
        theirs = self.client.get("/api/settings/connections", headers=self.headers["admin_a"]).get_json()
        self.assertEqual(["voice-99"], [row["source_tenant_id"] for row in mine])
        self.assertEqual([], theirs)

    def test_a_pending_link_does_not_drive_outbound_sync(self):
        self.post_lead("9000000012", owner_email="owner@b.example")
        from routes.integrations import outbound_sync_tenant
        from routes.utils import LEGACY_TENANT_ID  # noqa: F401  (documents which tenant is "legacy")
        from flask import g
        g.tenant_id = 2
        self.assertEqual("env-fallback", outbound_sync_tenant("voice_ai", "env-fallback"))

    # -- unchanged behavior ------------------------------------------------

    def test_single_tenant_crm_keeps_routing_unmapped_sources_to_its_only_tenant(self):
        db.session.query(TenantSyncSource).delete()
        User.query.filter_by(tenant_id=2).delete()
        Tenant.query.filter_by(id=2).delete()
        db.session.commit()
        response = self.post_lead("9000000013", source_tenant_id="anything")
        self.assertEqual(201, response.status_code)
        self.assertEqual(1, Lead.query.filter_by(phone="9000000013").one().tenant_id)


if __name__ == "__main__":
    unittest.main()
