import hashlib
import hmac
import importlib.util
import json
import os
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch


class FakeResponse:
    status = 201
    content = True

    @staticmethod
    def read():
        return b'{"created":1,"updated":0}'


class FakeConnection:
    last = None

    def __init__(self, host, port=None, timeout=None):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.request_args = None
        FakeConnection.last = self

    def request(self, method, path, body=None, headers=None):
        self.request_args = (method, path, body, headers)

    @staticmethod
    def getresponse():
        return FakeResponse()

    @staticmethod
    def close():
        return None


class WhatsAppBotCRMIntegrationTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("OPENAI_API_KEY", "")
        sys.modules.setdefault("schedule", types.ModuleType("schedule"))
        bot_path = Path(__file__).resolve().parents[2] / "bot_updated.py"
        spec = importlib.util.spec_from_file_location("whatsapp_bot_for_test", bot_path)
        cls.bot = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.bot)

    def setUp(self):
        self.bot.CRM_API_URL = "https://crm.example.com/api/integrations/leads"
        self.bot.CRM_INTEGRATION_API_KEY = "test-api-key"
        self.bot.CRM_INTEGRATION_SIGNING_SECRET = "test-signing-secret"
        self.bot.CRM_PUSH_RETRY_COUNT = 1
        self.bot.BOT_ADMIN_API_KEY = "test-bot-admin-key-with-enough-entropy"

    def test_admin_routes_require_header_auth_and_ignore_query_secrets(self):
        client = self.bot.app.test_client()

        protected_requests = [
            ("get", "/send-summary"),
            ("get", "/stats"),
            ("get", "/ollama-status"),
            ("get", "/admin"),
            ("get", "/admin1"),
            ("get", "/whatsappaichatbot"),
            ("get", "/whatsapp_ai_chatbot"),
            ("get", "/api/chats"),
            ("get", "/api/chats/download"),
            ("post", "/api/upload-knowledge"),
            ("get", "/api/knowledge-status"),
            ("get", "/test-summary"),
        ]
        for method, path in protected_requests:
            with self.subTest(path=path):
                response = getattr(client, method)(path)
                self.assertEqual(response.status_code, 401)

        self.assertEqual(
            client.get("/stats?secret=test-bot-admin-key-with-enough-entropy").status_code,
            401,
        )

        with (
            patch.object(self.bot, "today_stats", return_value={"messages": 1}),
            patch.object(self.bot, "new_users_today", return_value=2),
            patch.object(self.bot, "today_active_users", return_value=3),
        ):
            response = client.get(
                "/stats",
                headers={"X-Bot-Admin-Key": self.bot.BOT_ADMIN_API_KEY},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["Cache-Control"], "no-store")

    def test_bearer_auth_is_supported_for_admin_routes(self):
        client = self.bot.app.test_client()

        with (
            patch.object(self.bot, "today_stats", return_value={}),
            patch.object(self.bot, "new_users_today", return_value=0),
            patch.object(self.bot, "today_active_users", return_value=0),
        ):
            response = client.get(
                "/stats",
                headers={"Authorization": f"Bearer {self.bot.BOT_ADMIN_API_KEY}"},
            )

        self.assertEqual(response.status_code, 200)

    def test_missing_server_admin_key_fails_closed(self):
        client = self.bot.app.test_client()
        self.bot.BOT_ADMIN_API_KEY = ""

        response = client.get("/stats")

        self.assertEqual(response.status_code, 503)

    def test_public_health_does_not_disclose_internal_configuration(self):
        response = self.bot.app.test_client().get("/")
        payload = response.get_json()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(payload["status"], "running")
        self.assertNotIn("openai", payload)
        self.assertNotIn("ollama", payload)
        self.assertNotIn("knowledge", payload)
        self.assertNotIn("summary", payload)

    def test_meta_webhook_authentication_remains_available(self):
        client = self.bot.app.test_client()
        self.bot.VERIFY_TOKEN = "meta-verify-token"
        self.bot.META_APP_SECRET = "meta-app-secret"

        verification = client.get(
            "/webhook?hub.mode=subscribe&hub.verify_token=meta-verify-token&hub.challenge=verified"
        )
        raw_body = b'{"object":"ignored-test-object"}'
        signature = "sha256=" + hmac.new(
            self.bot.META_APP_SECRET.encode("utf-8"), raw_body, hashlib.sha256
        ).hexdigest()
        delivery = client.post(
            "/webhook",
            data=raw_body,
            headers={"Content-Type": "application/json", "X-Hub-Signature-256": signature},
        )

        self.assertEqual(verification.status_code, 200)
        self.assertEqual(verification.data, b"verified")
        self.assertEqual(delivery.status_code, 200)

    def test_summary_failure_does_not_return_a_traceback(self):
        client = self.bot.app.test_client()

        with patch.object(self.bot, "run_daily_summary", side_effect=RuntimeError("private detail")):
            response = client.get(
                "/test-summary",
                headers={"X-Bot-Admin-Key": self.bot.BOT_ADMIN_API_KEY},
            )

        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.get_json(), {"error": "Summary test failed"})
        self.assertNotIn(b"private detail", response.data)

    def test_signed_push_sends_summary_and_leaves_classification_to_crm(self):
        with patch.object(self.bot.http.client, "HTTPSConnection", FakeConnection):
            result = self.bot.push_lead_to_crm(
                phone="+91 98765 43210",
                name="Priya",
                text="Please call me today",
                notes="Main enquiry: GenAI course\nRequested action: Call today",
            )

        self.assertTrue(result)
        method, path, body, headers = FakeConnection.last.request_args
        payload = json.loads(body.decode("utf-8"))
        self.assertEqual(method, "POST")
        self.assertEqual(path, "/api/integrations/leads")
        self.assertEqual(payload["external_id"], "whatsapp:919876543210")
        self.assertEqual(payload["source_system"], "whatsapp")
        self.assertIn("GenAI course", payload["notes"])
        self.assertNotIn("tag", payload)
        self.assertNotIn("lead_score", payload)
        self.assertNotIn("status", payload)
        expected_signature = hmac.new(
            self.bot.CRM_INTEGRATION_SIGNING_SECRET.encode("utf-8"),
            headers["X-CRM-Timestamp"].encode("utf-8") + b"." + body,
            hashlib.sha256,
        ).hexdigest()
        self.assertEqual(headers["X-CRM-Signature"], expected_signature)

    def test_crm_notes_use_llm_summary_and_include_latest_message(self):
        transcript = "[User 10:00] Share the fees\n[Bot 10:01] Our team can help\n[User 10:02] Call me today"
        generated = "Main enquiry: GenAI fees\nLatest customer message: Call me today"
        with patch.object(self.bot, "ask_llm_summary", return_value=generated) as summarize:
            notes = self.bot.crm_conversation_notes("Priya", transcript)

        self.assertEqual(notes, generated)
        self.assertEqual(self.bot.latest_customer_message(transcript), "Call me today")
        self.assertIn("Do not classify the lead", summarize.call_args.args[0])


if __name__ == "__main__":
    unittest.main()
