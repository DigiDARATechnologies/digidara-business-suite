"""Multi-tenant gaps found in the 7 Oct 2026 review:
- AI follow-ups matched tasks by lead *name* across every tenant;
- follow-up templates were picked from any tenant;
- leads/tasks could be assigned to (and notify) another tenant's user;
- WhatsApp replies matched by phone could land in another tenant's campaign.
"""

import unittest

from extensions import db
from models import AIFollowUpTemplate, CampaignRecipient, Task, User
from routes import ai_followups
from routes.leads import assignable_staff
from routes.utils import tenant_context
from services.campaign_service import recipient_for_reply_phone

from tests import test_tenant_isolation as _iso


class TwoTenantCase(unittest.TestCase):
    """Reuse the two-tenant fixture without re-running its own tests."""
    setUp = _iso.TenantIsolationTestCase.setUp
    tearDown = _iso.TenantIsolationTestCase.tearDown
    _set_company_settings = _iso.TenantIsolationTestCase._set_company_settings


class FollowUpIsolationTests(TwoTenantCase):
    def test_context_ignores_other_tenants_tasks_with_the_same_lead_name(self):
        db.session.add(Task(title="B secret task", status="pending", tenant_id=2, related_type="lead",
                            related_name=self.lead_a.name, assigned_to=self.admin_b.id, created_by=self.admin_b.id))
        db.session.commit()
        self.assertNotIn("B secret task", ai_followups.build_context(self.lead_a))
        self.assertIsNone(ai_followups.skip_reason(self.lead_a))

    def test_template_comes_from_the_leads_own_tenant(self):
        for tenant_id, body in ((1, "Hello from A"), (2, "Hello from B")):
            db.session.add(AIFollowUpTemplate(tenant_id=tenant_id, temperature="warm", sequence_step=1,
                                              template_body=body, description="t", is_active=True))
        db.session.commit()
        self.lead_b.tag = "warm"
        self.assertEqual(ai_followups.template_for(self.lead_b, 1).template_body, "Hello from B")


class AssignmentIsolationTests(TwoTenantCase):
    def setUp(self):
        super().setUp()
        self.staff_b = User(name="Staff B", email="staff@b.example", role="staff", is_active=1, tenant_id=2)
        self.staff_b.set_password("Staff@1234")
        db.session.add(self.staff_b)
        db.session.commit()

    def test_lead_cannot_be_assigned_to_another_tenants_user(self):
        with self.app.test_request_context(), tenant_context(1):
            self.assertIsNone(assignable_staff(self.staff_b.id))
        with self.app.test_request_context(), tenant_context(2):
            self.assertEqual(assignable_staff(self.staff_b.id).id, self.staff_b.id)

    def test_task_cannot_be_assigned_to_another_tenants_user(self):
        response = self.client.post("/api/tasks/", headers=self.headers_a,
                                    json={"title": "Call back", "assigned_to": self.staff_b.id})
        self.assertEqual(response.status_code, 400)
        self.assertIsNone(Task.query.filter_by(title="Call back").first())

    def test_task_cannot_point_at_another_tenants_lead_or_task(self):
        bad_lead = self.client.post("/api/tasks/", headers=self.headers_a,
                                    json={"title": "Peek", "related_type": "lead", "related_id": self.lead_b.id})
        bad_dependency = self.client.post("/api/tasks/", headers=self.headers_a,
                                          json={"title": "Peek 2", "dependency_task_id": self.task_b.id})
        self.assertEqual((bad_lead.status_code, bad_dependency.status_code), (400, 400))

    def test_task_update_cannot_reassign_across_tenants(self):
        response = self.client.put(f"/api/tasks/{self.task_a.id}", headers=self.headers_a,
                                   json={"assigned_to": self.staff_b.id})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(db.session.get(Task, self.task_a.id).assigned_to, self.admin_a.id)

    def test_own_tenant_assignment_still_works(self):
        response = self.client.post("/api/tasks/", headers=self.headers_a,
                                    json={"title": "Own task", "assigned_to": self.admin_a.id,
                                          "related_type": "lead", "related_id": self.lead_a.id})
        self.assertEqual(response.status_code, 201)


class WhatsAppReplyIsolationTests(TwoTenantCase):
    def setUp(self):
        super().setUp()
        for tenant_id, campaign in ((1, self.campaign_a), (2, self.campaign_b)):
            db.session.add(CampaignRecipient(tenant_id=tenant_id, campaign_id=campaign.id,
                                             normalized_phone="919000000009", status="delivered"))
        db.session.commit()

    def test_reply_goes_to_the_tenant_owning_the_business_number(self):
        self.assertEqual(recipient_for_reply_phone("919000000009", "b-phone-id").tenant_id, 2)
        self.assertEqual(recipient_for_reply_phone("919000000009", "a-phone-id").tenant_id, 1)

    def test_ambiguous_reply_is_not_guessed(self):
        self.assertIsNone(recipient_for_reply_phone("919000000009", "unknown-number"))

    def test_unambiguous_reply_still_matches_without_number(self):
        CampaignRecipient.query.filter_by(tenant_id=2).delete()
        db.session.commit()
        self.assertEqual(recipient_for_reply_phone("919000000009", "").tenant_id, 1)
