import os
import unittest
from unittest.mock import MagicMock, patch

from fastapi import HTTPException

from app.api.auth import TeamMemberInput, create_admin, current_admin
from app.api.call import read_call_log
from app.api.chat import ChatRequest, website_assistant
from app.api.insights import analytics_report, dashboard_summary, usage_summary
from app.api.lead_score import get_customer_memory, list_lead_qualifications
from app.schemas.customer import CustomerCreate
from app.services import (
    call_log_service,
    campaign_service,
    customer_service,
    telephony_service,
)
from app.services.auth_service import decode_token, issue_token


class AuthenticationTenantContextTests(unittest.TestCase):
    def test_token_carries_signed_tenant_context(self):
        user = {
            "id": 7,
            "tenant_id": 42,
            "email": "admin@example.com",
            "role_code": "admin",
        }
        with patch.dict(os.environ, {"JWT_SECRET": "x" * 40}):
            claims = decode_token(issue_token(user))
        self.assertEqual(42, claims["tenant_id"])

    def test_current_admin_rejects_token_database_tenant_mismatch(self):
        db = MagicMock()
        db.cursor.return_value.fetchone.return_value = {
            "id": 7,
            "tenant_id": 99,
            "email": "admin@example.com",
            "full_name": "Admin",
            "role_code": "admin",
            "is_active": True,
        }
        with patch("app.api.auth.decode_token", return_value={
            "sub": 7, "tenant_id": 42,
        }):
            with self.assertRaises(HTTPException) as raised:
                current_admin("Bearer token", db)
        self.assertEqual(401, raised.exception.status_code)

    def test_created_admin_inherits_authenticated_tenant(self):
        db = MagicMock()
        db.cursor.return_value.lastrowid = 18
        with patch("app.api.auth.hash_password", return_value="hash"), \
             patch("app.services.plan_service.check_seat_available"):
            create_admin(
                TeamMemberInput(
                    full_name="Second Admin",
                    email="second@example.com",
                    password="long-password",
                ),
                admin={"id": 7, "tenant_id": 42},
                db=db,
            )
        first_insert = db.cursor.return_value.execute.call_args_list[0]
        membership_insert = db.cursor.return_value.execute.call_args_list[1]
        audit_insert = db.cursor.return_value.execute.call_args_list[2]
        self.assertEqual(42, first_insert.args[1][0])
        self.assertEqual((18, 42, "agent"), membership_insert.args[1])
        self.assertEqual((42, 7, "18", '{"role_code": "agent"}'), audit_insert.args[1])


class TenantScopedServiceTests(unittest.TestCase):
    def test_customer_reads_and_writes_include_tenant(self):
        db = MagicMock()
        db.cursor.return_value.fetchone.return_value = None
        self.assertIsNone(customer_service.get_customer_by_id(db, 5, 42))
        read = db.cursor.return_value.execute.call_args
        self.assertIn("tenant_id = %s", read.args[0])
        self.assertEqual((5, 42), read.args[1])

        with patch.object(
            customer_service, "get_customer_by_id", return_value={"id": 8}
        ) as get_created:
            customer_service.create_customer(
                db,
                42,
                CustomerCreate(
                    name="Tenant Customer", email="same@example.com",
                    phone="9384283226",
                    language="english",
                ),
            )
        insert = db.cursor.return_value.execute.call_args
        self.assertIn("tenant_id", insert.args[0])
        self.assertEqual(42, insert.args[1][0])
        get_created.assert_called_once_with(db, db.cursor.return_value.lastrowid, 42)

    def test_campaign_and_call_reads_include_tenant(self):
        db = MagicMock()
        db.cursor.return_value.fetchone.return_value = None
        campaign_service.get_campaign_by_id(db, 3, 42)
        campaign_read = db.cursor.return_value.execute.call_args
        self.assertEqual((3, 42), campaign_read.args[1])

        call_log_service.get_call_log_by_id(db, 9, 42)
        call_read = db.cursor.return_value.execute.call_args
        self.assertIn("tenant_id = %s", call_read.args[0])
        self.assertEqual((9, 42), call_read.args[1])

    def test_foreign_call_detail_is_returned_as_not_found(self):
        with patch(
            "app.api.call.call_log_service.get_call_log_by_id", return_value=None
        ) as lookup:
            with self.assertRaises(HTTPException) as raised:
                read_call_log(9, admin={"tenant_id": 42}, db=MagicMock())
        self.assertEqual(404, raised.exception.status_code)
        lookup.assert_called_once_with(unittest.mock.ANY, 9, 42)

    def test_outbound_call_rejects_foreign_customer_or_campaign_context(self):
        db = MagicMock()
        db.cursor.return_value.fetchone.return_value = None
        provider = MagicMock()
        provider.name = "plivo"
        with patch.object(
            telephony_service, "get_telephony_provider", return_value=provider
        ):
            result = telephony_service.start_outbound_call(
                db, 42, 5, "9876543210", 3
            )
        self.assertEqual("invalid_context", result["status"])
        provider.create_call.assert_not_called()
        query = db.cursor.return_value.execute.call_args
        self.assertEqual((3, 42, 5, 42), query.args[1])


class TenantScopedAggregateTests(unittest.TestCase):
    @staticmethod
    def _empty_db():
        db = MagicMock()
        cursor = db.cursor.return_value
        cursor.fetchone.return_value = {}
        cursor.fetchall.return_value = []
        return db

    def test_all_analytics_queries_receive_tenant_filter(self):
        for function in (dashboard_summary, usage_summary, analytics_report):
            with self.subTest(function=function.__name__):
                db = self._empty_db()
                function(admin={"tenant_id": 42}, db=db)
                for executed in db.cursor.return_value.execute.call_args_list:
                    sql, params = executed.args
                    self.assertIn("tenant_id", sql)
                    self.assertIn(42, tuple(params))

    def test_indirect_lead_and_memory_queries_join_through_customer_tenant(self):
        db = self._empty_db()
        list_lead_qualifications(admin={"tenant_id": 42}, db=db)
        qualification_query = db.cursor.return_value.execute.call_args
        self.assertIn("c.tenant_id = %s", qualification_query.args[0])
        self.assertEqual(42, qualification_query.args[1][0])

        get_customer_memory(5, admin={"tenant_id": 42}, db=db)
        memory_query = db.cursor.return_value.execute.call_args
        self.assertIn("JOIN customers", memory_query.args[0])
        self.assertEqual((5, 42), memory_query.args[1])

    def test_dashboard_assistant_filters_and_persists_same_tenant(self):
        db = self._empty_db()
        with patch("app.api.chat._assistant_completion", return_value={"content": "reply"}):
            website_assistant(
                ChatRequest(message="metrics", page="dashboard"),
                user={"id": 7, "tenant_id": 42, "role_code": "admin"},
                db=db,
            )
        calls = db.cursor.return_value.execute.call_args_list
        for executed in calls:
            if executed.args[0].lstrip().upper().startswith(("SELECT", "INSERT")):
                self.assertIn("tenant_id", executed.args[0])
                self.assertIn(42, tuple(executed.args[1]))

    def test_dashboard_assistant_prompt_grounds_in_app_help_not_business_knowledge(self):
        """The 'Ask DigiDara' widget answers platform-usage questions plus the
        tenant's own live data -- never any org's business/course knowledge."""
        db = self._empty_db()
        with patch("app.api.chat._assistant_completion", return_value={"content": "reply"}) as reply_mock:
            website_assistant(
                ChatRequest(message="how do I create a campaign?", page="/campaigns"),
                user={"id": 7, "tenant_id": 42, "role_code": "admin"},
                db=db,
            )
        messages = reply_mock.call_args.args[0]
        self.assertIn("APP GUIDE", messages[0]["content"])
        self.assertIn("campaign name, an objective", messages[0]["content"])
        self.assertNotIn("courses/services in retrieved knowledge", messages[0]["content"])
        self.assertEqual("how do I create a campaign?", messages[-1]["content"])

if __name__ == "__main__":
    unittest.main()
