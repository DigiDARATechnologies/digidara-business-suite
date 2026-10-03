"""Tenant-specific Company Profile API contract tests (no database required)."""
import json
import pytest
from decimal import Decimal
from unittest.mock import patch

from flask import Flask, g

from routes.settings import company_bp


class Cursor:
    def __init__(self, rows):
        self.rows = list(rows)
        self.executed = []

    def execute(self, sql, params=None):
        self.executed.append((sql, params))

    def fetchone(self):
        return self.rows.pop(0) if self.rows else None

    def close(self):
        pass


class Connection:
    def __init__(self, cursor):
        self._cursor = cursor
        self.committed = False

    def cursor(self, dictionary=False):
        return self._cursor

    def commit(self):
        self.committed = True

    def close(self):
        pass


def _client():
    app = Flask(__name__)

    @app.before_request
    def context():
        g.tenant_id = 22
        g.user_id = 5
        g.user_role = "COMPANY_ADMIN"
        g.permissions = frozenset({"*"})

    app.register_blueprint(company_bp, url_prefix="/api/company")
    return app.test_client()


def test_get_returns_only_the_callers_tenant_profile_and_extended_details():
    cursor = Cursor([{
        "id": 9,
        "tenant_id": 22,
        "company_name": "Tenant Twenty Two",
        "profile_details": json.dumps({"mission": "Tenant mission", "unknown": "discard"}),
        "shift_start": None,
        "shift_end": None,
    }])
    with patch("routes.settings.get_db_connection", return_value=Connection(cursor)):
        response = _client().get("/api/company/")

    assert response.status_code == 200
    assert response.json["data"]["company_name"] == "Tenant Twenty Two"
    assert response.json["data"]["profile_details"] == {"mission": "Tenant mission"}
    assert cursor.executed[0][1] == (22,)


def test_save_updates_only_the_callers_tenant_and_persists_allowlisted_details():
    cursor = Cursor([(9,)])
    conn = Connection(cursor)
    payload = {
        "company_name": "Tenant Twenty Two Updated",
        "tax_id": "TAX-22",
        "profile_details": {
            "mission": "Our own mission",
            "founderName": "Tenant Founder",
            "tenant_id": "attempted overwrite",
        },
    }
    with patch("routes.settings.get_db_connection", return_value=conn), \
         patch("routes.settings.write_audit"):
        response = _client().post("/api/company/", json=payload)

    assert response.status_code == 200
    update_sql, update_params = cursor.executed[1]
    assert "WHERE id=%s AND tenant_id=%s" in update_sql
    assert update_params[-2:] == (9, 22)
    stored_details = json.loads(update_params[-3])
    assert stored_details == {"mission": "Our own mission", "founderName": "Tenant Founder"}
    assert conn.committed is True


def test_save_rejects_non_object_profile_details():
    cursor = Cursor([])
    with patch("routes.settings.get_db_connection", return_value=Connection(cursor)):
        response = _client().post("/api/company/", json={"company_name": "Acme", "profile_details": "bad"})

    assert response.status_code == 400
    assert cursor.executed == []


@pytest.mark.parametrize("malicious_url", [
    "javascript:alert(document.domain)",
    "data:text/html,<script>alert(1)</script>",
    "vbscript:msgbox(1)",
])
def test_save_rejects_non_http_company_profile_links(malicious_url):
    cursor = Cursor([])
    with patch("routes.settings.get_db_connection", return_value=Connection(cursor)):
        response = _client().post("/api/company/", json={
            "company_name": "Acme",
            "profile_details": {"linkedin": malicious_url, "website": "https://acme.test"},
        })

    assert response.status_code == 400
    assert response.json["fields"] == ["linkedin"]
    assert cursor.executed == []


def test_save_accepts_http_and_https_company_profile_links():
    cursor = Cursor([(9,)])
    with patch("routes.settings.get_db_connection", return_value=Connection(cursor)), \
         patch("routes.settings.write_audit"):
        response = _client().post("/api/company/", json={
            "company_name": "Acme",
            "profile_details": {
                "website": "https://acme.test",
                "linkedin": "http://linkedin.example/acme",
            },
        })

    assert response.status_code == 200


def test_save_persists_tenant_office_geofence_configuration():
    cursor = Cursor([(9,)])
    conn = Connection(cursor)
    with patch("routes.settings.get_db_connection", return_value=conn), \
         patch("routes.settings.write_audit"):
        response = _client().post("/api/company/", json={
            "company_name": "Acme",
            "gps_fence": True,
            "office_latitude": "12.9715987",
            "office_longitude": "77.5945627",
            "geofence_radius_meters": "150",
        })

    assert response.status_code == 200
    update_sql, update_params = cursor.executed[1]
    assert "office_latitude=%s" in update_sql
    assert "office_longitude=%s" in update_sql
    assert "geofence_radius_meters=%s" in update_sql
    assert update_params[-6:-3] == (Decimal("12.9715987"), Decimal("77.5945627"), 150)


def test_save_rejects_enabled_fence_without_office_coordinates():
    cursor = Cursor([])
    with patch("routes.settings.get_db_connection", return_value=Connection(cursor)):
        response = _client().post("/api/company/", json={
            "company_name": "Acme",
            "gps_fence": True,
            "geofence_radius_meters": 100,
        })

    assert response.status_code == 400
    assert "required" in response.json["message"]
    assert cursor.executed == []


@pytest.mark.parametrize("field,value", [
    ("office_latitude", 91),
    ("office_longitude", -181),
    ("geofence_radius_meters", 24),
    ("geofence_radius_meters", 5001),
])
def test_save_rejects_invalid_office_geofence_values(field, value):
    payload = {
        "company_name": "Acme",
        "gps_fence": False,
        "office_latitude": 10,
        "office_longitude": 20,
        "geofence_radius_meters": 100,
        field: value,
    }
    cursor = Cursor([])
    with patch("routes.settings.get_db_connection", return_value=Connection(cursor)):
        response = _client().post("/api/company/", json=payload)

    assert response.status_code == 400
    assert cursor.executed == []
