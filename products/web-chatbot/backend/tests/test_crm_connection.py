import hashlib
import hmac
import json
import os
from types import SimpleNamespace
from unittest.mock import MagicMock,patch
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from auth import AuthenticatedUser,current_user
from database import get_db
from routers.crm_connection import router
import crm_connection_service as service

@pytest.fixture
def client():
    app=FastAPI();app.include_router(router)
    app.dependency_overrides[current_user]=lambda: AuthenticatedUser("owner","tenant-A","owner@example.test","owner")
    db=MagicMock();db.get.return_value=SimpleNamespace(name="Workspace A")
    app.dependency_overrides[get_db]=lambda:db
    return TestClient(app),app

@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setenv("CRM_INTEGRATION_URL","https://crm.example.com/api/integrations/leads")
    monkeypatch.setenv("CRM_INTEGRATION_API_KEY","test-service-key")
    monkeypatch.setenv("CRM_INTEGRATION_SIGNING_SECRET","test-signing-secret")
    monkeypatch.delenv("CRM_CONNECT_BASE_URL",raising=False)

def test_owner_connect_uses_session_tenant_and_signed_operator_url(client,configured):
    c,_=client;r=MagicMock(status_code=200);r.json.return_value={"connected":True,"crm_workspace_name":"CRM A"}
    with patch("crm_connection_service.httpx.post",return_value=r) as post:
        response=c.post("/api/crm-connection",json={"code":"ABCD-EFGH-JKLM","tenant_id":"tenant-B"})
    assert response.status_code==200
    assert post.call_args.args[0]=="https://crm.example.com/api/integrations/connect/redeem"
    kwargs=post.call_args.kwargs;body=kwargs["content"];payload=json.loads(body)
    assert payload["source_tenant_id"]=="tenant-A"
    assert payload["source_system"]=="chatbot"
    assert not kwargs["follow_redirects"]
    headers=kwargs["headers"]
    assert headers["X-CRM-Signature"]==hmac.new(b"test-signing-secret",headers["X-CRM-Timestamp"].encode()+b"."+body,hashlib.sha256).hexdigest()

def test_non_owner_cannot_manage_connection(client,configured):
    c,app=client;app.dependency_overrides[current_user]=lambda:AuthenticatedUser("member","tenant-A","member@example.test","member")
    with patch("crm_connection_service.httpx.post") as post:
        assert c.post("/api/crm-connection",json={"code":"code"}).status_code==403
        assert c.delete("/api/crm-connection").status_code==403
    post.assert_not_called()

def test_status_unlink_and_expired_code(client,configured):
    c,_=client;r=MagicMock(status_code=200);r.json.return_value={"connected":False}
    with patch("crm_connection_service.httpx.post",return_value=r) as post:
        assert c.get("/api/crm-connection").json()["connected"] is False
        assert c.delete("/api/crm-connection").json()["connected"] is False
        assert post.call_args.args[0].endswith("/connect/unlink")
        r.status_code=400;r.json.return_value={"message":"This connect code has expired"}
        assert c.post("/api/crm-connection",json={"code":"expired"}).status_code==400

def test_unconfigured_connection_has_safe_error(client,monkeypatch):
    c,_=client;monkeypatch.delenv("CRM_INTEGRATION_API_KEY",raising=False)
    assert c.get("/api/crm-connection").status_code==503
