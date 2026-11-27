import os
import unittest
from datetime import datetime, timedelta

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-lead-multi-filter-secret"
os.environ["JWT_SECRET_KEY"] = "test-lead-multi-filter-jwt-secret"

from flask_jwt_extended import create_access_token

from app import create_app
from extensions import db
from models import Lead, Tenant, User


class LeadMultiValueFilterTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(TESTING=True)
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        db.session.add(Tenant(id=1, name="Test Tenant", slug="test-tenant", status="active"))
        db.session.flush()

        admin = User(name="Admin", email="admin@example.com", role="admin", is_active=1, tenant_id=1)
        admin.set_password("Admin@1234")
        self.staff_a = User(name="Asha", email="asha@example.com", role="staff", is_active=1, tenant_id=1)
        self.staff_a.set_password("Staff@1234")
        self.staff_b = User(name="Bala", email="bala@example.com", role="staff", is_active=1, tenant_id=1)
        self.staff_b.set_password("Staff@1234")
        db.session.add_all([admin, self.staff_a, self.staff_b])
        db.session.flush()

        now = datetime(2026, 11, 1, 9, 0)

        def lead(name, offset, **fields):
            return Lead(name=name, phone=f"90000000{offset:02d}", service="Course",
                        created_at=now - timedelta(minutes=offset), tenant_id=1, **fields)

        db.session.add_all([
            lead("Won web", 1, status="won", source="website", tag="hot", assigned_to=self.staff_a.id),
            lead("Lost referral", 2, status="lost", source="referral", tag="cold",
                 lost_reason="Payment too high", assigned_to=self.staff_b.id),
            lead("Lost silent", 3, status="lost", source="website", tag="warm", lost_reason="No response"),
            lead("Lost blank", 4, status="lost", source="website", tag="warm", lost_reason=None),
            lead("New web", 5, status="new", source="website", tag="new"),
            lead("Contacted ref", 6, status="contacted", source="referral", tag="hot"),
            lead("Voice", 7, status="qualified", source="inperson", source_system="voice_ai", tag="cold"),
            lead("Bot whatsapp", 8, status="new", source="chatbot", source_system="chatbot",
                 source_channel="whatsapp", tag="new"),
            lead("Direct whatsapp", 9, status="closed", source="whatsapp", tag="new"),
        ])
        db.session.commit()

        self.headers = {"Authorization": f"Bearer {create_access_token(identity=str(admin.id))}"}
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def names(self, **params):
        response = self.client.get("/api/leads/", headers=self.headers, query_string={**params, "per_page": 200})
        self.assertEqual(response.status_code, 200, response.get_json())
        return sorted(item["name"] for item in response.get_json()["items"])

    def test_single_values_keep_their_existing_meaning(self):
        self.assertEqual(self.names(status="won"), ["Won web"])
        self.assertEqual(self.names(source="referral"), ["Contacted ref", "Lost referral"])
        self.assertEqual(self.names(tag="hot"), ["Contacted ref", "Won web"])
        self.assertEqual(self.names(tag="all"), self.names())
        self.assertEqual(self.names(source_system="voice_ai"), ["Voice"])
        self.assertEqual(self.names(stage="open"), ["Bot whatsapp", "Contacted ref", "New web", "Voice"])
        self.assertEqual(self.names(status="lost", lost_reason="Not specified"), ["Lost blank"])
        self.assertEqual(self.names(assigned_to=str(self.staff_a.id)), ["Won web"])

    def test_multiple_statuses_match_any(self):
        self.assertEqual(self.names(status="won,lost"), ["Lost blank", "Lost referral", "Lost silent", "Won web"])

    def test_open_stage_combines_with_other_statuses(self):
        self.assertEqual(
            self.names(stage="open", status="won"),
            ["Bot whatsapp", "Contacted ref", "New web", "Voice", "Won web"],
        )

    def test_multiple_sources_and_systems_match_any(self):
        self.assertEqual(self.names(source="referral,whatsapp"),
                         ["Bot whatsapp", "Contacted ref", "Direct whatsapp", "Lost referral"])
        self.assertEqual(self.names(source="referral", source_system="voice_ai"),
                         ["Contacted ref", "Lost referral", "Voice"])
        self.assertEqual(self.names(source_system="voice_ai,chatbot"), ["Bot whatsapp", "Voice"])

    def test_multiple_priorities_staff_and_lost_reasons(self):
        self.assertEqual(self.names(tag="hot,cold"), ["Contacted ref", "Lost referral", "Voice", "Won web"])
        self.assertEqual(self.names(assigned_to=f"{self.staff_a.id},{self.staff_b.id}"), ["Lost referral", "Won web"])
        self.assertEqual(self.names(status="lost", lost_reason="Payment too high,Not specified"), ["Lost blank", "Lost referral"])

    def test_filters_on_different_fields_still_combine_with_and(self):
        self.assertEqual(self.names(status="won,lost", source="website"), ["Lost blank", "Lost silent", "Won web"])
        self.assertEqual(self.names(status="lost", tag="warm,cold", lost_reason="No response"), ["Lost silent"])

    def test_overview_and_export_use_the_same_multi_value_filters(self):
        overview = self.client.get("/api/leads/overview", headers=self.headers,
                                   query_string={"status": "won,lost"}).get_json()
        self.assertEqual(overview["total"], 4)
        self.assertEqual(overview["statuses"], {"won": 1, "lost": 3})

    def test_blank_and_repeated_values_are_ignored(self):
        self.assertEqual(self.names(status=" won , ,won,"), ["Won web"])
        self.assertEqual(self.names(status=""), self.names())


if __name__ == "__main__":
    unittest.main()
