"""One-time manual workspace linking: CRM Settings generates a connect code,
the source product (Voice AI) redeems it server-to-server with the signed
integration headers, and that link is the only thing that routes its leads
into this CRM tenant."""
import hashlib
import hmac
import json
import os
import time
import unittest
from datetime import datetime, timedelta

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-connect-secret-key-over-32-bytes"
os.environ["JWT_SECRET_KEY"] = "test-connect-jwt-key-over-32-bytes!!"

from flask_jwt_extended import create_access_token

from app import create_app
from extensions import db
from models import IntegrationConnectCode, Tenant, TenantSyncSource, User

API_KEY = "connect-api-key"
SIGNING_SECRET = "connect-signing-secret"


class IntegrationConnectTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(
            TESTING=True,
            GROQ_API_KEY="",
            CRM_INTEGRATION_API_KEY=API_KEY,
            CRM_INTEGRATION_SIGNING_SECRET=SIGNING_SECRET,
        )
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        db.session.add_all([
            Tenant(id=7, name="DigiDARA Technologies", slug="digidara", status="active"),
            Tenant(id=8, name="Other Co", slug="other", status="active"),
        ])
        db.session.flush()
        self.admin = self._user(7, "admin", "owner@example.com")
        self.staff = self._user(7, "employee", "staff@example.com")
        self.other_admin = self._user(8, "admin", "other@example.com")
        db.session.commit()
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def _user(self, tenant_id, role, email):
        user = User(name=email, email=email, role=role, is_active=1, tenant_id=tenant_id)
        user.set_password("Password@123")
        db.session.add(user)
        db.session.flush()
        return user

    def _auth(self, user):
        return {"Authorization": f"Bearer {create_access_token(identity=str(user.id))}"}

    def _signed(self, path, payload, api_key=API_KEY):
        body = json.dumps(payload).encode()
        timestamp = str(int(time.time()))
        signature = hmac.new(SIGNING_SECRET.encode(), timestamp.encode() + b"." + body, hashlib.sha256).hexdigest()
        return self.client.post(path, data=body, headers={
            "Content-Type": "application/json",
            "X-CRM-API-Key": api_key,
            "X-CRM-Timestamp": timestamp,
            "X-CRM-Signature": signature,
        })

    def _code(self, user=None, product="voice-ai"):
        response = self.client.post(f"/api/integrations/connections/{product}/code", headers=self._auth(user or self.admin))
        self.assertEqual(response.status_code, 201)
        return response.get_json()["code"]

    def _redeem(self, code, source_tenant_id="42", name="DigiDARA"):
        return self._signed("/api/integrations/connect/redeem", {
            "code": code, "source_system": "voice_ai",
            "source_tenant_id": source_tenant_id, "source_tenant_name": name,
        })

    def test_admin_code_redeems_into_a_mapping_for_their_tenant(self):
        response = self._redeem(self._code())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["crm_workspace_name"], "DigiDARA Technologies")
        mapping = TenantSyncSource.query.one()
        self.assertEqual((mapping.crm_tenant_id, mapping.source_tenant_id, mapping.source_tenant_name), (7, "42", "DigiDARA"))

        listed = self.client.get("/api/integrations/connections", headers=self._auth(self.admin)).get_json()["items"]
        self.assertEqual([item["source_tenant_id"] for item in listed], ["42"])
        other = self.client.get("/api/integrations/connections", headers=self._auth(self.other_admin)).get_json()["items"]
        self.assertEqual(other, [])

    def test_code_is_stored_only_as_a_hash(self):
        code = self._code()
        stored = IntegrationConnectCode.query.one()
        self.assertNotIn(code.replace("-", ""), stored.code_hash)

    def test_code_is_single_use(self):
        code = self._code()
        self.assertEqual(self._redeem(code).status_code, 200)
        self.assertEqual(self._redeem(code, source_tenant_id="43").status_code, 400)

    def test_expired_code_is_rejected(self):
        code = self._code()
        IntegrationConnectCode.query.update({"expires_at": datetime.utcnow() - timedelta(seconds=1)})
        db.session.commit()
        self.assertEqual(self._redeem(code).status_code, 400)
        self.assertEqual(TenantSyncSource.query.count(), 0)

    def test_new_code_retires_the_previous_one(self):
        first = self._code()
        second = self._code()
        self.assertEqual(self._redeem(first).status_code, 400)
        self.assertEqual(self._redeem(second).status_code, 200)

    def test_redeem_requires_the_signed_integration_headers(self):
        code = self._code()
        response = self._signed("/api/integrations/connect/redeem", {
            "code": code, "source_system": "voice_ai", "source_tenant_id": "42",
        }, api_key="wrong-key")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(TenantSyncSource.query.count(), 0)

    def test_only_admins_generate_codes(self):
        response = self.client.post("/api/integrations/connections/voice-ai/code", headers=self._auth(self.staff))
        self.assertEqual(response.status_code, 403)

    def test_workspace_linked_elsewhere_cannot_be_taken_over(self):
        self.assertEqual(self._redeem(self._code(self.other_admin)).status_code, 200)
        response = self._redeem(self._code())
        self.assertEqual(response.status_code, 409)
        self.assertEqual(TenantSyncSource.query.one().crm_tenant_id, 8)

    def test_crm_tenant_links_only_one_voice_workspace(self):
        self.assertEqual(self._redeem(self._code()).status_code, 200)
        response = self.client.post("/api/integrations/connections/voice-ai/code", headers=self._auth(self.admin))
        self.assertEqual(response.status_code, 409)

    def test_status_and_unlink_from_the_source_product(self):
        self._redeem(self._code())
        status = self._signed("/api/integrations/connect/status", {"source_system": "voice_ai", "source_tenant_id": "42"})
        self.assertTrue(status.get_json()["connected"])
        self._signed("/api/integrations/connect/unlink", {"source_system": "voice_ai", "source_tenant_id": "42"})
        status = self._signed("/api/integrations/connect/status", {"source_system": "voice_ai", "source_tenant_id": "42"})
        self.assertFalse(status.get_json()["connected"])

    def test_crm_admin_disconnects_only_their_own_link(self):
        self._redeem(self._code())
        mapping_id = TenantSyncSource.query.one().id
        response = self.client.delete(f"/api/integrations/connections/{mapping_id}", headers=self._auth(self.other_admin))
        self.assertEqual(response.status_code, 404)
        response = self.client.delete(f"/api/integrations/connections/{mapping_id}", headers=self._auth(self.admin))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(TenantSyncSource.query.count(), 0)

    def test_automation_link_is_one_time_and_independent_of_voice(self):
        self._redeem(self._code())
        code = self._code(product="automation")
        payload = {"code":code,"source_system":"chatbot","source_tenant_id":"automation-uuid","source_tenant_name":"Automation"}
        self.assertEqual(self._signed("/api/integrations/connect/redeem",payload).status_code,200)
        self.assertEqual(self._signed("/api/integrations/connect/redeem",payload).status_code,400)
        self.assertEqual(TenantSyncSource.query.filter_by(crm_tenant_id=7).count(),2)
        code2 = self._code(self.other_admin,product="automation")
        self.assertEqual(self._signed("/api/integrations/connect/redeem",{**payload,"code":code2}).status_code,409)

    def test_voice_code_cannot_be_redeemed_for_automation(self):
        code = self._code()
        self.assertEqual(self._signed("/api/integrations/connect/redeem", {"code":code,"source_system":"chatbot","source_tenant_id":"automation-uuid"}).status_code,400)


if __name__ == "__main__":
    unittest.main()
