"""BUG-008 (Voice AI Bugs, Medium): no rate limits or upload size caps on cost-incurring endpoints.

Nothing bounded a request body or how often one user could trigger paid work
(LLM chat, outbound calls, bulk uploads, knowledge-base writes, provisioning), so
a single user/token could run up provider spend or exhaust memory with one upload.
"""

import os
import unittest
from unittest.mock import MagicMock, patch

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.api import request_limits
from app.api.auth import current_admin, current_user
from app.api.request_limits import LIMITER, MaxBodySizeMiddleware, rate_limit
from app.database.db import get_db
from app.main import app as real_app


def _tiny_app():
    tiny = FastAPI()
    tiny.add_middleware(MaxBodySizeMiddleware)

    @tiny.post("/echo")
    async def echo(payload: dict):
        return {"keys": len(payload)}

    @tiny.post("/limited", dependencies=[Depends(rate_limit("test-limited", 3))])
    def limited():
        return {"ok": True}

    return tiny


class BodySizeTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"MAX_REQUEST_BYTES": "2048"})
        env.start()
        self.addCleanup(env.stop)
        self.client = TestClient(_tiny_app())

    def test_a_declared_oversized_body_is_413_before_it_is_read(self):
        response = self.client.post("/echo", content=b"x" * 5000, headers={"Content-Type": "application/json"})
        self.assertEqual(413, response.status_code)
        self.assertIn("too large", response.json()["detail"])

    def test_a_streamed_body_without_content_length_is_also_bounded(self):
        def chunks():
            for _ in range(20):
                yield b"a" * 512  # 10 KB of chunked data

        response = self.client.post("/echo", content=chunks(), headers={"Content-Type": "application/json"})
        self.assertEqual(413, response.status_code)

    def test_normal_and_boundary_sized_requests_pass(self):
        self.assertEqual(200, self.client.post("/echo", json={"a": 1}).status_code)
        body = b'{"k":"' + b"v" * (2048 - 8) + b'"}'
        self.assertEqual(2048, len(body))
        self.assertEqual(200, self.client.post("/echo", content=body, headers={"Content-Type": "application/json"}).status_code)

    def test_a_junk_content_length_does_not_crash_the_middleware(self):
        response = self.client.post("/echo", json={"a": 1}, headers={"Content-Length-X": "abc"})
        self.assertEqual(200, response.status_code)

    def test_the_real_app_rejects_an_oversized_body_on_any_route(self):
        with patch.dict(os.environ, {"MAX_REQUEST_BYTES": "1024"}):
            response = TestClient(real_app).post("/calls/run-sheet", content=b"z" * 4096, headers={"Content-Type": "application/json"})
        self.assertEqual(413, response.status_code)


class RateLimiterTests(unittest.TestCase):
    def setUp(self):
        LIMITER.reset()
        self.addCleanup(LIMITER.reset)
        self.client = TestClient(_tiny_app())

    def test_the_call_over_the_limit_is_429_with_retry_after(self):
        codes = [self.client.post("/limited").status_code for _ in range(5)]
        self.assertEqual([200, 200, 200, 429, 429], codes)
        blocked = self.client.post("/limited")
        self.assertGreaterEqual(int(blocked.headers["Retry-After"]), 1)
        self.assertIn("Too many requests", blocked.json()["detail"])

    def test_each_caller_has_their_own_bucket(self):
        for _ in range(3):
            self.client.post("/limited", headers={"Authorization": "Bearer user-a"})
        self.assertEqual(429, self.client.post("/limited", headers={"Authorization": "Bearer user-a"}).status_code)
        self.assertEqual(200, self.client.post("/limited", headers={"Authorization": "Bearer user-b"}).status_code)

    def test_slots_free_up_after_the_window(self):
        with patch.object(request_limits.time, "monotonic", return_value=1000.0):
            self.assertEqual(0.0, LIMITER.check(("k", "c"), 1, 60))
            self.assertGreater(LIMITER.check(("k", "c"), 1, 60), 0)
        with patch.object(request_limits.time, "monotonic", return_value=1061.0):
            self.assertEqual(0.0, LIMITER.check(("k", "c"), 1, 60))

    def test_limits_are_tunable_from_the_environment(self):
        with patch.dict(os.environ, {"RATE_LIMIT_TEST_LIMITED_PER_MIN": "1"}):
            codes = [self.client.post("/limited").status_code for _ in range(2)]
        self.assertEqual([200, 429], codes)


class WiredEndpointsTests(unittest.TestCase):
    def setUp(self):
        LIMITER.reset()
        self.addCleanup(LIMITER.reset)
        user = lambda: {"tenant_id": 1, "id": 1, "role_code": "admin"}
        real_app.dependency_overrides[current_user] = user
        real_app.dependency_overrides[current_admin] = user
        real_app.dependency_overrides[get_db] = lambda: MagicMock()
        self.addCleanup(real_app.dependency_overrides.clear)
        self.client = TestClient(real_app, raise_server_exceptions=False)

    def _hammer(self, method, path, limit, **kwargs):
        codes = [getattr(self.client, method)(path, headers={"Authorization": "Bearer u"}, **kwargs).status_code for _ in range(limit + 2)]
        self.assertNotIn(429, codes[:limit], f"{path}: the first {limit} calls must not be limited")
        self.assertEqual([429, 429], codes[limit:], f"{path}: calls beyond {limit}/min must be 429")

    def test_llm_chat_routes_are_limited(self):
        self._hammer("post", "/assistant/chat", 20, json={"message": "hi"})

    def test_campaign_save_is_limited(self):
        self._hammer("post", "/campaigns", 20, json={"campaign_name": "n", "objective": "o", "ai_prompt": "p"})

    def test_outbound_call_start_is_limited(self):
        self._hammer("post", "/calls/start/1/1", 30)

    def test_bulk_calling_endpoints_share_one_budget(self):
        codes = []
        for index in range(12):
            path = "/calls/run-sheet" if index % 2 else "/calls/run-upload"
            codes.append(self.client.post(path, headers={"Authorization": "Bearer u"}, json={"campaign_id": 1, "sheet_url": "x"}).status_code)
        self.assertEqual([429, 429], codes[10:])

    def test_provisioning_is_limited(self):
        self._hammer("post", "/provisioning/plivo/numbers/buy", 5, data={"number": "+918000000000", "compliance_application_id": "c"})


class UploadCapsTests(unittest.TestCase):
    def setUp(self):
        LIMITER.reset()
        self.addCleanup(LIMITER.reset)
        user = lambda: {"tenant_id": 1, "id": 1, "role_code": "admin"}
        real_app.dependency_overrides[current_user] = user
        real_app.dependency_overrides[current_admin] = user
        real_app.dependency_overrides[get_db] = lambda: MagicMock()
        self.addCleanup(real_app.dependency_overrides.clear)
        self.client = TestClient(real_app, raise_server_exceptions=False)

    def test_run_upload_rejects_a_file_over_the_cap_with_413_and_never_parses_it(self):
        with patch("app.api.call.campaign_service.get_campaign_by_id", return_value={"id": 1}), \
             patch("app.api.call.MAX_UPLOAD_BYTES", 1024), \
             patch("app.api.call.bulk_upload_service.parse_file") as parse:
            response = self.client.post("/calls/run-upload", data={"campaign_id": "1"}, files={"file": ("leads.csv", b"a" * 5000, "text/csv")})
        self.assertEqual(413, response.status_code, response.text[:150])
        parse.assert_not_called()

    def test_run_upload_rejects_too_many_rows(self):
        rows = [{"row_number": i, "name": "n", "phone": "9000000000"} for i in range(50)]
        with patch("app.api.call.campaign_service.get_campaign_by_id", return_value={"id": 1}), \
             patch("app.api.call.MAX_BULK_ROWS", 10), \
             patch("app.api.call.bulk_upload_service.parse_file", return_value=rows), \
             patch("app.api.call.bulk_upload_service.create_batch") as create:
            response = self.client.post("/calls/run-upload", data={"campaign_id": "1"}, files={"file": ("leads.csv", b"name,phone\n", "text/csv")})
        self.assertEqual(400, response.status_code)
        self.assertIn("Too many rows", response.json()["detail"])
        create.assert_not_called()

    def test_knowledge_base_upload_over_the_cap_is_413(self):
        with patch("app.api.tenant_knowledge.MAX_UPLOAD_BYTES", 1024):
            response = self.client.post(
                "/tenant-knowledge-base/documents",
                data={"collection": "faq", "doc_id": "d1", "lang": "en"},
                files={"file": ("big.txt", b"a" * 5000, "text/plain")},
            )
        self.assertEqual(413, response.status_code, response.text[:150])


if __name__ == "__main__":
    unittest.main()
