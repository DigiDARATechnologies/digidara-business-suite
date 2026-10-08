import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("WHATSAPP_TOKEN_ENCRYPTION_KEY", "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0=")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import HTTPException
from pydantic import ValidationError

from crypto_utils import decrypt_short_lived, encrypt_short_lived
from routers.messenger import _page_from_selection
from schemas import MessengerConnectRequest


def _selection(agent_id: str) -> str:
    return encrypt_short_lived(json.dumps({
        "agent_id": agent_id,
        "pages": {"111": {"token": "page-token-111", "name": "Shop A"}},
    }))


class MessengerPagePickerTest(unittest.TestCase):
    def test_picked_page_returns_its_token(self):
        self.assertEqual(_page_from_selection(_selection("agent-1"), "agent-1", "111"), ("page-token-111", "Shop A"))

    def test_selection_cannot_be_redeemed_by_another_agent(self):
        with self.assertRaises(HTTPException) as ctx:
            _page_from_selection(_selection("agent-1"), "agent-2", "111")
        self.assertEqual(ctx.exception.status_code, 400)

    def test_page_outside_the_login_is_rejected(self):
        with self.assertRaises(HTTPException):
            _page_from_selection(_selection("agent-1"), "agent-1", "999")

    def test_tampered_or_expired_selection_is_rejected(self):
        with self.assertRaises(HTTPException):
            _page_from_selection("not-a-real-token", "agent-1", "111")
        token = _selection("agent-1")
        with patch("time.time", return_value=10**10):
            self.assertIsNone(decrypt_short_lived(token, 900))

    def test_connect_request_needs_exactly_one_credential(self):
        MessengerConnectRequest(selection_token="x", page_id="111")
        MessengerConnectRequest(code="x", page_id="111")
        with self.assertRaises(ValidationError):
            MessengerConnectRequest(page_id="111")
        with self.assertRaises(ValidationError):
            MessengerConnectRequest(selection_token="x", code="y", page_id="111")


if __name__ == "__main__":
    unittest.main()
