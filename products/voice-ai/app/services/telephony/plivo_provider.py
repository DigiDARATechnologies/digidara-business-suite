"""Plivo implementation of the provider-neutral telephony contract."""

from __future__ import annotations

import os
import re
from typing import Any, Mapping

from .base import CallDetails, CreateCallResult


def _value(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _tenant_ids(name: str) -> set[int]:
    return {int(value.strip()) for value in os.getenv(name, "").split(",") if value.strip().isdigit()}


def automatic_machine_hangup_enabled(tenant_id: int | None) -> bool:
    """Whether Plivo answering-machine detection may hang up this workspace's calls.

    Off by default. 2026-11-18: it hung up 5 of 6 answered outbound calls to
    real people in workspace 42 about five seconds after pickup
    (conversation_end_reason='voicemail_detected'); most Indian mobiles have no
    voicemail, so it mostly caught humans. A call that does reach a machine is
    still ended by the AI's inactivity timeout.

    Opt in with PLIVO_MACHINE_HANGUP_TENANT_IDS (comma-separated IDs, or "all").
    PLIVO_NO_MACHINE_HANGUP_TENANT_IDS still opts a workspace out and wins.
    """
    if tenant_id is not None and int(tenant_id) in _tenant_ids("PLIVO_NO_MACHINE_HANGUP_TENANT_IDS"):
        return False
    if os.getenv("PLIVO_MACHINE_HANGUP_TENANT_IDS", "").strip().lower() in {"all", "*"}:
        return True
    return tenant_id is not None and int(tenant_id) in _tenant_ids("PLIVO_MACHINE_HANGUP_TENANT_IDS")


class PlivoProvider:
    name = "plivo"

    def __init__(
        self, auth_id: str | None = None, auth_token: str | None = None,
        from_number: str | None = None, client: Any = None, tenant_id: int | None = None,
    ) -> None:
        self.auth_id = (auth_id or os.getenv("PLIVO_AUTH_ID") or "").strip()
        self.auth_token = (auth_token or os.getenv("PLIVO_AUTH_TOKEN") or "").strip()
        raw_from_number = (from_number or os.getenv("PLIVO_FROM_NUMBER") or "").strip()
        # Plivo requires numeric caller IDs in E.164. Be tolerant of spaces and
        # display punctuation copied from the console, but always send E.164.
        self.from_number = (
            f"+{re.sub(r'[^0-9]', '', raw_from_number)}"
            if raw_from_number.startswith("+")
            else raw_from_number
        )
        self._client = client
        self.tenant_id = tenant_id

    @property
    def client(self) -> Any:
        if self._client is None:
            try:
                import plivo
            except ImportError as exc:
                raise RuntimeError(
                    "The Plivo SDK is not installed. Run pip install -r app/requirements.txt."
                ) from exc
            self._client = plivo.RestClient(self.auth_id, self.auth_token)
        return self._client

    def is_configured(self) -> bool:
        placeholders = {"", "your_plivo_auth_id", "your_plivo_auth_token", "your_plivo_number"}
        return (
            self.auth_id not in placeholders
            and self.auth_token not in placeholders
            and self.from_number not in placeholders
        )

    def create_call(
        self, *, to: str, answer_url: str, ring_url: str,
        hangup_url: str, fallback_url: str, time_limit_seconds: int,
    ) -> CreateCallResult:
        machine_options = ({"machine_detection": "hangup", "machine_detection_time": 5000}
                           if automatic_machine_hangup_enabled(self.tenant_id) else {})
        response = self.client.calls.create(
            from_=self.from_number,
            to_=to,
            answer_url=answer_url,
            answer_method="POST",
            ring_url=ring_url,
            ring_method="POST",
            hangup_url=hangup_url,
            hangup_method="POST",
            fallback_url=fallback_url,
            fallback_method="POST",
            time_limit=time_limit_seconds,
            **machine_options,
        )
        request_id = str(_value(response, "request_uuid") or "")
        if not request_id:
            raise RuntimeError("Plivo accepted no request UUID")
        return CreateCallResult(
            provider=self.name,
            request_id=request_id,
            metadata={"api_id": _value(response, "api_id"), "message": _value(response, "message")},
        )

    def terminate_call(self, *, call_id: str | None, request_id: str | None) -> None:
        if call_id:
            self.client.calls.delete(call_id)
        elif request_id:
            self.client.calls.cancel(request_id)
        else:
            raise ValueError("A provider call ID or request ID is required")

    def get_call(self, call_id: str) -> CallDetails:
        item = self.client.calls.get(call_uuid=call_id)
        return CallDetails(
            provider=self.name,
            call_id=call_id,
            status=_value(item, "call_state") or _value(item, "call_status"),
            duration_seconds=int(_value(item, "call_duration", 0) or 0),
            billed_duration_seconds=int(
                _value(item, "billed_duration", _value(item, "bill_duration", 0)) or 0
            ),
            cost_usd=abs(float(_value(item, "total_amount", 0) or 0)),
            metadata={"hangup_cause": _value(item, "hangup_cause_name")},
        )

    def get_recording(self, recording_id: str) -> tuple[bytes, str]:
        import requests

        recording = self.client.recordings.get(recording_id=recording_id)
        url = str(_value(recording, "recording_url") or "")
        if not url:
            raise RuntimeError("Plivo recording URL is unavailable")
        response = requests.get(
            url, auth=(self.auth_id, self.auth_token), timeout=30,
            allow_redirects=True,
        )
        response.raise_for_status()
        content_type = response.headers.get("Content-Type", "audio/mpeg").split(";", 1)[0]
        return response.content, content_type

    def delete_recording(self, recording_id: str) -> None:
        """Permanently remove one recording from the configured Plivo account."""
        if not recording_id or not re.fullmatch(r"[A-Za-z0-9-]{10,100}", recording_id):
            raise ValueError("Invalid provider recording ID")
        self.client.recordings.delete(recording_id=recording_id)

    def validate_callback(
        self, *, method: str, url: str, nonce: str,
        signature: str, params: Mapping[str, Any],
    ) -> bool:
        if not nonce or not signature or not self.auth_token:
            return False
        try:
            from plivo.utils import validate_v3_signature
        except ImportError:
            return False
        if method.upper() == "GET":
            return bool(validate_v3_signature(
                "GET", url, nonce, self.auth_token, signature
            ))
        return bool(validate_v3_signature(
            method.upper(), url, nonce, self.auth_token, signature, dict(params)
        ))
