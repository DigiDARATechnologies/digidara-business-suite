"""Phase 1 security hardening: headers, request validation, uploads,
throttling and password policy / Argon2id hashing."""

import base64
import io
import os
import tempfile
import unittest
import zipfile
from datetime import datetime, timedelta
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-hardening-secret"
os.environ["JWT_SECRET_KEY"] = "test-hardening-jwt-secret"

from flask_jwt_extended import create_access_token
from werkzeug.security import generate_password_hash

from app import create_app
from extensions import db
from models import AuthSession, Customer, CustomerDocument, Lead, Tenant, User
from security import attachment_disposition
from services.password_policy import password_policy_error


STRONG_PASSWORD = "Tangerine!Orbit42"
PDF_BYTES = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"
PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 24


def docx_bytes():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("word/document.xml", "<w:document/>")
    return buffer.getvalue()


class HardeningBase(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.app = create_app()
        self.app.config.update(TESTING=True, CUSTOMER_DOCUMENT_DIR=self.directory.name)
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        db.session.add(Tenant(id=1, name="Test Tenant", slug="test-tenant", status="active",
                              extra_user_count=5, subscription_status="active"))
        db.session.flush()
        self.admin = User(name="Admin Person", email="admin@example.com", login_id="admin", role="admin",
                          is_active=1, tenant_id=1, phone="9000000001")
        self.admin.set_password("Admin@1234")
        self.other = User(name="Other Admin", email="other@example.com", login_id="other", role="admin",
                          is_active=1, tenant_id=1, phone="9000000002")
        self.other.set_password("Admin@1234")
        db.session.add_all([self.admin, self.other])
        db.session.flush()
        lead = Lead(name="Doc Customer", phone="9000000701", service="Course", tenant_id=1)
        db.session.add(lead)
        db.session.flush()
        self.customer = Customer(lead_id=lead.id, name="Doc Customer", phone="9000000701", service="Course", tenant_id=1)
        db.session.add(self.customer)
        db.session.commit()
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()
        self.directory.cleanup()

    def headers(self, user=None):
        user = user or self.admin
        return {"Authorization": f"Bearer {create_access_token(identity=str(user.id))}"}


class SecurityHeadersTestCase(HardeningBase):
    def test_api_responses_carry_security_headers(self):
        for response in (self.client.get("/api/health"), self.client.get("/api/does-not-exist")):
            self.assertEqual(response.headers["X-Frame-Options"], "DENY")
            self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
            self.assertIn("max-age=31536000", response.headers["Strict-Transport-Security"])
            self.assertIn("frame-ancestors 'none'", response.headers["Content-Security-Policy"])
            self.assertIn("camera=()", response.headers["Permissions-Policy"])
            self.assertEqual(response.headers["Cache-Control"], "no-store")

    def test_attachment_disposition_neutralises_header_injection(self):
        value = attachment_disposition('evil\r\nSet-Cookie: x=1"; ../../run.pdf')
        self.assertNotIn("\r", value)
        self.assertNotIn("\n", value)
        self.assertTrue(value.startswith('attachment; filename="run.pdf"'))
        self.assertIn("filename*=UTF-8''run.pdf", value)


class RequestValidationTestCase(HardeningBase):
    def test_malformed_scalar_and_array_bodies_are_rejected(self):
        malformed = self.client.post("/api/auth/login", data="{oops", content_type="application/json")
        self.assertEqual(malformed.status_code, 400)
        for body in ([1, 2], "text", 5):
            response = self.client.post("/api/leads", json=body, headers=self.headers())
            self.assertEqual(response.status_code, 400, body)

    def test_documented_array_ingestion_endpoint_still_accepts_lists(self):
        response = self.client.post("/api/integrations/leads", json=[{"name": "x"}])
        self.assertNotEqual(response.get_json().get("message"), "Request body must be a JSON object.")

    def test_deeply_nested_body_is_rejected(self):
        body = current = {}
        for _ in range(40):
            current["n"] = {}
            current = current["n"]
        response = self.client.post("/api/leads", json=body, headers=self.headers())
        self.assertEqual(response.status_code, 400)
        self.assertIn("nested", response.get_json()["message"])

    def test_login_schema_rejects_wrong_types_and_unknown_fields(self):
        wrong_type = self.client.post("/api/auth/login", json={"email": 123, "password": "x", "login_type": "admin"})
        self.assertEqual(wrong_type.status_code, 400)
        operator = self.client.post("/api/auth/login", json={"email": "admin", "password": {"$ne": ""}, "login_type": "admin"})
        self.assertEqual(operator.status_code, 400)
        unknown = self.client.post("/api/auth/login", json={"email": "admin", "password": "x", "login_type": "admin", "role": "admin"})
        self.assertEqual(unknown.status_code, 400)
        self.assertIn("role", unknown.get_json()["message"])

    def test_valid_login_still_reaches_credential_check(self):
        response = self.client.post("/api/auth/login", json={"email": "admin@example.com", "password": "wrong", "login_type": "admin"})
        self.assertEqual(response.status_code, 401)


class PasswordPolicyTestCase(HardeningBase):
    def test_policy_rules(self):
        rejected = [
            "Short1!",                 # length
            "alllowercase123!",        # no upper
            "ALLUPPERCASE123!",        # no lower
            "NoDigitsHere!!x",         # no digit
            "NoSymbols12345x",         # no symbol
            "Qwertyuiop12!",           # breached once symbols are removed
            "Password@123456",         # common base word
            "Aaaaaaaa1!bcd",           # repeated characters
        ]
        for password in rejected:
            self.assertIsNotNone(password_policy_error(password), password)
        self.assertIsNotNone(password_policy_error("Priyanka#2026x", name="Priyanka Sharma"))
        self.assertIsNotNone(password_policy_error("Zx!priya.s9Q2", email="priya.s@example.com"))
        self.assertIsNone(password_policy_error(STRONG_PASSWORD, email="admin@example.com", name="Admin Person"))

    def test_new_hashes_use_argon2id(self):
        self.assertTrue(self.admin.password_hash.startswith("$argon2id$"))
        self.assertTrue(self.admin.check_password("Admin@1234"))
        self.assertFalse(self.admin.check_password("Admin@12345"))
        self.assertFalse(self.admin.check_password(None))

    def test_legacy_pbkdf2_hash_still_verifies_and_is_upgraded(self):
        self.admin.password_hash = generate_password_hash("Legacy@1234", method="pbkdf2:sha256")
        db.session.commit()
        self.assertFalse(self.admin.check_password("wrong"))
        self.assertTrue(self.admin.password_hash.startswith("pbkdf2:sha256"))
        self.assertTrue(self.admin.check_password("Legacy@1234"))
        self.assertTrue(self.admin.password_hash.startswith("$argon2id$"))
        self.assertTrue(self.admin.check_password("Legacy@1234"))

    def test_change_password_enforces_policy_and_revokes_other_sessions(self):
        now = datetime.utcnow()
        db.session.add(AuthSession(id="s-other", user_id=self.admin.id, refresh_jti="j-other", expires_at=now + timedelta(minutes=30)))
        db.session.commit()
        weak = self.client.post("/api/auth/change-password", headers=self.headers(), json={
            "current_password": "Admin@1234", "new_password": "weakpass", "new_password_confirmation": "weakpass",
        })
        self.assertEqual(weak.status_code, 400)
        self.assertEqual(weak.get_json()["code"], "weak_password")
        changed = self.client.post("/api/auth/change-password", headers=self.headers(), json={
            "current_password": "Admin@1234", "new_password": STRONG_PASSWORD, "new_password_confirmation": STRONG_PASSWORD,
        })
        self.assertEqual(changed.status_code, 200)
        db.session.expire_all()
        self.assertTrue(db.session.get(User, self.admin.id).check_password(STRONG_PASSWORD))
        self.assertIsNotNone(db.session.get(AuthSession, "s-other").revoked_at)

    def test_signup_rejects_weak_password(self):
        response = self.client.post("/api/auth/signup", json={
            "organization_name": "Weak Co", "full_name": "Weak Owner", "email": "owner@weak.example",
            "phone": "9876543210", "password": "password123", "password_confirmation": "password123",
            "accepted_terms": True,
        })
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["code"], "weak_password")
        self.assertIsNone(User.query.filter_by(email="owner@weak.example").first())

    def test_employee_creation_requires_strong_password(self):
        from services.tenant_role_service import ensure_system_roles
        ensure_system_roles(1)
        db.session.commit()
        payload = {
            "name": "New Staff", "phone": "9000000099", "email": "new.staff@example.com", "branch": "Chennai",
            "department": "Sales", "role": "staff", "password": "Staff@1234", "confirm_password": "Staff@1234",
        }
        weak = self.client.post("/api/employees", json=payload, headers=self.headers())
        self.assertEqual(weak.status_code, 400)
        payload.update(password=STRONG_PASSWORD, confirm_password=STRONG_PASSWORD)
        created = self.client.post("/api/employees", json=payload, headers=self.headers())
        self.assertEqual(created.status_code, 201, created.get_json())
        user = User.query.filter_by(email="new.staff@example.com").one()
        self.assertTrue(user.password_hash.startswith("$argon2id$"))


class DocumentUploadTestCase(HardeningBase):
    def upload(self, file_name, content, **extra):
        body = {"file_name": file_name, "file_size": len(content),
                "content_base64": base64.b64encode(content).decode("ascii"), **extra}
        return self.client.post(f"/api/customers/{self.customer.id}/documents", json=body, headers=self.headers())

    def test_dangerous_extensions_are_rejected(self):
        for name in ("run.exe", "page.html", "logo.svg", "script.sh", "batch.bat", "noext"):
            response = self.upload(name, b"MZ hello")
            self.assertEqual(response.status_code, 415, name)
        self.assertEqual(CustomerDocument.query.count(), 0)
        self.assertEqual(os.listdir(self.directory.name), [])

    def test_content_must_match_extension(self):
        self.assertEqual(self.upload("invoice.pdf", b"<html><script>alert(1)</script>").status_code, 415)
        self.assertEqual(self.upload("photo.png", PDF_BYTES).status_code, 415)
        self.assertEqual(self.upload("notes.txt", b"<script>alert(1)</script>").status_code, 415)
        self.assertEqual(self.upload("report.docx", b"PK\x03\x04garbage").status_code, 415)

    def test_valid_documents_are_stored_with_server_derived_mime(self):
        for name, content, mime in (
            ("invoice.pdf", PDF_BYTES, "application/pdf"),
            ("photo.png", PNG_BYTES, "image/png"),
            ("notes.txt", "plain notes – ok".encode("utf-8"), "text/plain"),
            ("letter.docx", docx_bytes(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
        ):
            response = self.upload(name, content, mime_type="text/html")
            self.assertEqual(response.status_code, 201, (name, response.get_json()))
            self.assertEqual(CustomerDocument.query.filter_by(file_name=name).one().mime_type, mime)

    def test_download_headers_are_safe_for_hostile_names(self):
        response = self.upload('a"\r\nX-Injected: 1.pdf', PDF_BYTES)
        self.assertEqual(response.status_code, 201)
        document = CustomerDocument.query.one()
        downloaded = self.client.get(f"/api/customers/{self.customer.id}/documents/{document.id}", headers=self.headers())
        self.assertEqual(downloaded.status_code, 200)
        self.assertEqual(downloaded.data, PDF_BYTES)
        self.assertNotIn("X-Injected", downloaded.headers)
        self.assertIn("sandbox", downloaded.headers["Content-Security-Policy"])
        self.assertEqual(downloaded.mimetype, "application/pdf")

    def test_legacy_html_document_is_served_inert(self):
        legacy = CustomerDocument(tenant_id=1, customer_id=self.customer.id, file_name="old.html", mime_type="text/html",
                                  file_size=4, content_base64=base64.b64encode(b"<b/>").decode("ascii"))
        db.session.add(legacy)
        db.session.commit()
        downloaded = self.client.get(f"/api/customers/{self.customer.id}/documents/{legacy.id}", headers=self.headers())
        self.assertEqual(downloaded.mimetype, "application/octet-stream")
        self.assertTrue(downloaded.headers["Content-Disposition"].startswith("attachment;"))

    def test_malware_scanner_verdicts(self):
        self.app.config.update(CLAMD_HOST="clamd.test")

        class FakeConnection:
            def __init__(self, reply):
                self.reply = reply
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def sendall(self, data):
                pass
            def recv(self, size):
                reply, self.reply = self.reply, b""
                return reply

        with patch("services.document_validation.socket.create_connection", return_value=FakeConnection(b"stream: Eicar-Test FOUND\0")):
            self.assertEqual(self.upload("eicar.txt", b"harmless test").status_code, 422)
        with patch("services.document_validation.socket.create_connection", side_effect=OSError("down")):
            self.assertEqual(self.upload("down.txt", b"harmless test").status_code, 503)
        self.assertEqual(CustomerDocument.query.count(), 0)
        with patch("services.document_validation.socket.create_connection", return_value=FakeConnection(b"stream: OK\0")):
            self.assertEqual(self.upload("clean.txt", b"harmless test").status_code, 201)

    def test_lead_import_requires_csv_extension(self):
        response = self.client.post("/api/leads/import", headers=self.headers(), content_type="multipart/form-data",
                                    data={"form_key": "course_enquiry", "file": (io.BytesIO(b"<html>"), "leads.html")})
        self.assertEqual(response.status_code, 415)


class ThrottlingTestCase(HardeningBase):
    def setUp(self):
        super().setUp()
        self.app.config.update(API_RATE_LIMITS_IN_TESTING=True, EXPORT_RATE_LIMIT="2", AI_CHAT_RATE_LIMIT="2")

    def test_exports_are_limited_per_user(self):
        statuses = [self.client.get("/api/customers/export", headers=self.headers()).status_code for _ in range(3)]
        self.assertEqual(statuses, [200, 200, 429])
        limited = self.client.get("/api/reports/export", headers=self.headers())
        self.assertEqual(limited.status_code, 429)
        self.assertIn("Retry-After", limited.headers)
        self.assertEqual(limited.get_json()["code"], "rate_limited")
        # Another user's budget is independent.
        self.assertEqual(self.client.get("/api/customers/export", headers=self.headers(self.other)).status_code, 200)

    def test_ai_chat_is_limited_per_user(self):
        from routes.ai_copilot import result
        with patch("routes.ai_copilot.planned_database_answer", side_effect=lambda *a, **k: (result("ok", "OK", ["leads"]), "test-model")):
            statuses = [
                self.client.post("/api/ai-chat/ask", json={"prompt": "How many leads?"}, headers=self.headers()).status_code
                for _ in range(3)
            ]
        self.assertNotEqual(statuses[0], 429)
        self.assertNotEqual(statuses[1], 429)
        self.assertEqual(statuses[2], 429)

    def test_limits_can_be_disabled(self):
        self.app.config.update(API_RATE_LIMITS_ENABLED=False)
        statuses = {self.client.get("/api/customers/export", headers=self.headers()).status_code for _ in range(4)}
        self.assertEqual(statuses, {200})


if __name__ == "__main__":
    unittest.main()
