import json
import time
from pathlib import Path

import jwt
import pytest

from shared_identity import (
    CONTRACT_VERSION,
    ISSUER,
    ServiceIdentityError,
    canonical_tenant_id,
    issue_service_token,
    require_matching_event_tenant,
    verify_service_token,
)


KEY_ID = "voice-tenant-42-v1"
SECRET = "test-only-service-secret-000000000000000000"


@pytest.fixture(autouse=True)
def service_registry(monkeypatch):
    monkeypatch.setenv("DIGIDARA_SERVICE_IDENTITIES_JSON", json.dumps({KEY_ID: {
        "service_id": "voice",
        "secret": SECRET,
        "enabled": True,
        "tenant_ids": ["42"],
        "audiences": ["crm"],
        "scopes": ["crm.leads.write", "crm.leads.read"],
    }}))


def token(**overrides):
    values = {"tenant_id": 42, "audience": "crm", "scopes": ["crm.leads.write"]}
    values.update(overrides)
    return issue_service_token(KEY_ID, **values)


def test_canonical_tenant_representation():
    assert canonical_tenant_id(42) == canonical_tenant_id("42") == "42"
    for invalid in (None, True, 0, -1, "", "042", "tenant-42", 2**63):
        with pytest.raises(ServiceIdentityError):
            canonical_tenant_id(invalid)


def test_valid_tenant_bound_token_and_safe_context():
    context = verify_service_token(token(), audience="crm", required_scope="crm.leads.write", expected_service_id="voice")
    assert context.tenant_id == "42"
    assert context.service_id == "voice"
    assert set(context.safe_log_fields()) == {"service_id", "tenant_id", "audience", "scopes", "token_id"}
    assert SECRET not in repr(context.safe_log_fields())


@pytest.mark.parametrize("value", ["", "malformed", None])
def test_missing_or_malformed_token_is_rejected(value):
    with pytest.raises(ServiceIdentityError):
        verify_service_token(value, audience="crm", required_scope="crm.leads.write")


def test_tampered_signature_is_rejected():
    value = token()
    header, payload, signature = value.split(".")
    signature = ("A" if signature[0] != "A" else "B") + signature[1:]
    with pytest.raises(ServiceIdentityError):
        verify_service_token(f"{header}.{payload}.{signature}", audience="crm", required_scope="crm.leads.write")


def test_expired_token_is_rejected():
    now = int(time.time())
    expired = jwt.encode({"iss": ISSUER, "sub": "voice", "aud": "crm", "tid": "42", "scope": ["crm.leads.write"], "iat": now-20, "exp": now-10, "jti": "expired", "ver": CONTRACT_VERSION}, SECRET, algorithm="HS256", headers={"kid": KEY_ID})
    with pytest.raises(ServiceIdentityError):
        verify_service_token(expired, audience="crm", required_scope="crm.leads.write")


def test_consumer_rejects_token_lifetime_above_contract_maximum():
    now = int(time.time())
    overlong = jwt.encode({"iss": ISSUER, "sub": "voice", "aud": "crm", "tid": "42", "scope": ["crm.leads.write"], "iat": now, "exp": now+301, "jti": "overlong", "ver": CONTRACT_VERSION}, SECRET, algorithm="HS256", headers={"kid": KEY_ID})
    with pytest.raises(ServiceIdentityError):
        verify_service_token(overlong, audience="crm", required_scope="crm.leads.write")


def test_wrong_audience_service_scope_and_tenant_are_rejected():
    with pytest.raises(ServiceIdentityError):
        verify_service_token(token(), audience="people", required_scope="crm.leads.write")
    with pytest.raises(ServiceIdentityError):
        verify_service_token(token(), audience="crm", required_scope="crm.leads.write", expected_service_id="other")
    with pytest.raises(ServiceIdentityError):
        verify_service_token(token(), audience="crm", required_scope="crm.admin")
    with pytest.raises(ServiceIdentityError):
        issue_service_token(KEY_ID, tenant_id=43, audience="crm", scopes=["crm.leads.write"])


def test_credential_authority_cannot_be_escalated():
    with pytest.raises(ServiceIdentityError):
        issue_service_token(KEY_ID, tenant_id=42, audience="people", scopes=["crm.leads.write"])
    with pytest.raises(ServiceIdentityError):
        issue_service_token(KEY_ID, tenant_id=42, audience="crm", scopes=["crm.admin"])
    with pytest.raises(ServiceIdentityError):
        issue_service_token(KEY_ID, tenant_id=42, audience="crm", scopes=["crm.leads.write"], ttl_seconds=301)


def test_disabled_and_removed_credentials_are_rejected(monkeypatch):
    issued = token()
    disabled = {KEY_ID: {"service_id": "voice", "secret": SECRET, "enabled": False, "tenant_ids": ["42"], "audiences": ["crm"], "scopes": ["crm.leads.write"]}}
    monkeypatch.setenv("DIGIDARA_SERVICE_IDENTITIES_JSON", json.dumps(disabled))
    with pytest.raises(ServiceIdentityError):
        verify_service_token(issued, audience="crm", required_scope="crm.leads.write")


def test_event_body_tenant_is_informational_and_must_match_token():
    context = verify_service_token(token(), audience="crm", required_scope="crm.leads.write")
    assert require_matching_event_tenant(context, 42) == "42"
    with pytest.raises(ServiceIdentityError):
        require_matching_event_tenant(context, 43)


def test_registry_missing_or_invalid_fails_closed(monkeypatch):
    monkeypatch.delenv("DIGIDARA_SERVICE_IDENTITIES_JSON")
    with pytest.raises(ServiceIdentityError):
        issue_service_token(KEY_ID, tenant_id=42, audience="crm", scopes=["crm.leads.write"])
    monkeypatch.setenv("DIGIDARA_SERVICE_IDENTITIES_JSON", "not-json")
    with pytest.raises(ServiceIdentityError):
        verify_service_token("anything", audience="crm", required_scope="crm.leads.write")


def test_language_neutral_contract_matches_reference_implementation():
    contract = json.loads((Path(__file__).parents[3] / "contracts" / "shared_identity_v1.json").read_text())
    assert contract["version"] == CONTRACT_VERSION
    assert contract["issuer"] == ISSUER
    assert contract["service_token"]["maximum_lifetime_seconds"] == 300
    assert contract["service_token"]["voice_to_crm"] == {
        "service_id": "voice", "audience": "crm", "scope": "crm.leads.write"
    }
