import datetime

import jwt
import pytest

from config import Config
from crm_sso import CRM_SSO_TOKEN_TTL_SECONDS, issue_crm_sso_token

SECRET = "test-only-people-crm-sso-secret-00000000000"


@pytest.fixture(autouse=True)
def sso_secret(monkeypatch):
    monkeypatch.setattr(Config, "PEOPLE_CRM_SSO_SECRET", SECRET)


def test_returns_none_when_secret_is_not_configured(monkeypatch):
    monkeypatch.setattr(Config, "PEOPLE_CRM_SSO_SECRET", "")
    assert issue_crm_sso_token("a@example.com", "Ada", "COMPANY_ADMIN", 17) is None


def test_token_carries_the_expected_claims_and_is_verifiable_with_the_shared_secret():
    token = issue_crm_sso_token("ada@example.com", "Ada Lovelace", "HR_ADMIN", 17)
    claims = jwt.decode(token, SECRET, algorithms=["HS256"], audience="crm")
    assert claims["iss"] == "people"
    assert claims["aud"] == "crm"
    assert claims["email"] == "ada@example.com"
    assert claims["name"] == "Ada Lovelace"
    assert claims["role"] == "HR_ADMIN"
    assert claims["people_tenant_id"] == 17


@pytest.mark.parametrize("tenant_id", [None, 0, -1, True, "17"])
def test_invalid_tenant_membership_is_not_signed(tenant_id):
    with pytest.raises(ValueError):
        issue_crm_sso_token("ada@example.com", "Ada", "COMPANY_ADMIN", tenant_id)


def test_token_is_short_lived():
    token = issue_crm_sso_token("ada@example.com", "Ada", "EMPLOYEE", 17)
    claims = jwt.decode(token, SECRET, algorithms=["HS256"], audience="crm")
    lifetime = claims["exp"] - claims["iat"]
    assert lifetime == CRM_SSO_TOKEN_TTL_SECONDS


def test_token_signed_with_a_different_secret_does_not_verify():
    token = issue_crm_sso_token("ada@example.com", "Ada", "EMPLOYEE", 17)
    with pytest.raises(jwt.InvalidSignatureError):
        jwt.decode(token, "a-completely-different-secret", algorithms=["HS256"], audience="crm")


def test_token_is_rejected_once_expired(monkeypatch):
    """Freeze token creation in the past so real wall-clock time (which
    jwt.decode always checks against) has already passed its expiry."""
    frozen_past = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(
        seconds=CRM_SSO_TOKEN_TTL_SECONDS + 5
    )

    class _FrozenDatetime(datetime.datetime):
        @classmethod
        def now(cls, tz=None):
            return frozen_past

    monkeypatch.setattr(datetime, "datetime", _FrozenDatetime)
    token = issue_crm_sso_token("ada@example.com", "Ada", "EMPLOYEE", 17)
    monkeypatch.undo()  # decode must check against the real, current clock

    with pytest.raises(jwt.ExpiredSignatureError):
        jwt.decode(token, SECRET, algorithms=["HS256"], audience="crm")
