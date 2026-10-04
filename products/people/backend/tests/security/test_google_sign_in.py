"""Google sign-in for invited users (routes/google_auth.py, services/google_oidc.py)."""
import hashlib
import time
from urllib.parse import parse_qs, urlparse

import pytest
from flask import Flask

from config import Config
from routes import google_auth
from services import google_oidc

CLIENT = "client-123.apps.googleusercontent.com"


def _digest(v):
    return hashlib.sha256(v.encode()).hexdigest()


class FakeDB:
    """Just enough of MySQL for the three endpoints, keyed on SQL fragments."""

    def __init__(self):
        self.transactions = {}   # state_hash -> row
        self.codes = {}          # code_hash -> row
        self.identities = []     # dicts
        self.users = {}          # id -> row
        self.memberships = {}    # user_id -> list of membership rows
        self.tenants = {1: {"id": 1, "slug": "acme", "status": "ACTIVE"}, 2: {"id": 2, "slug": "globex", "status": "ACTIVE"}}
        self.sessions = []
        self.commits = 0
        self.next_id = 1000
        self.created = []        # (table, params) for company-creation inserts
        self.profiles, self.departments = [], []

    def add_user(self, uid, email, tenant_id=1, role="COMPANY_ADMIN", status="Active"):
        self.users[uid] = {"id": uid, "tenant_id": tenant_id, "email": email, "username": email.split("@")[0],
                           "employee_id": None, "account_status": status, "password_hash": "$2b$x"}
        self.memberships[uid] = [{"id": 100 + uid, "role": role, "tenant_id": tenant_id, "employee_id": None}]

    def connection(self):
        db = self

        class Conn:
            def cursor(self, dictionary=False):
                return Cursor(db)

            def commit(self):
                db.commits += 1

            def rollback(self):
                pass

            def close(self):
                pass

        return Conn()


class Cursor:
    def __init__(self, db):
        self.db, self.result, self.lastrowid = db, [], None

    def execute(self, sql, params=()):
        db, p = self.db, list(params or ())
        s = " ".join(sql.split())
        self.result = []
        if s.startswith("DELETE FROM oauth_login"):
            return
        if s.startswith("INSERT INTO oauth_login_transactions") and "company_name" in s:
            _id, state_hash, nonce, company, ttl = p
            db.transactions[state_hash] = {"id": _id, "nonce": nonce, "portal": "signup", "tenant_slug": None,
                                           "company_name": company, "live": 1, "consumed_at": None}
        elif s.startswith("INSERT INTO oauth_login_transactions"):
            _id, state_hash, nonce, portal, slug, ttl = p
            db.transactions[state_hash] = {"id": _id, "nonce": nonce, "portal": portal, "tenant_slug": slug,
                                           "company_name": None, "live": 1, "consumed_at": None}
        elif s.startswith("SELECT 1 FROM user_identities WHERE provider"):
            self.result = [{"1": 1}] if any(i["provider_subject"] == p[0] for i in db.identities) else []
        elif s.startswith("SELECT 1 FROM users WHERE LOWER(email)"):
            self.result = [{"1": 1}] if any(u["email"].lower() == p[0] for u in db.users.values()) else []
        elif s.startswith("SELECT 1 FROM tenants WHERE slug"):
            self.result = [{"1": 1}] if any(t["slug"] == p[0] for t in db.tenants.values()) else []
        elif s.startswith("INSERT INTO tenants"):
            db.next_id += 1; self.lastrowid = db.next_id
            db.tenants[self.lastrowid] = {"id": self.lastrowid, "name": p[0], "slug": p[1], "status": "ACTIVE"}
        elif s.startswith("INSERT INTO departments"):
            db.next_id += 1; self.lastrowid = db.next_id; db.departments.append((p[0], self.lastrowid))
        elif s.startswith("INSERT INTO employees"):
            db.next_id += 1; self.lastrowid = db.next_id; db.created.append(("employees", p))
        elif s.startswith("INSERT INTO users "):
            db.next_id += 1; self.lastrowid = db.next_id
            tid, eid, username, email, pw_hash = p
            db.users[self.lastrowid] = {"id": self.lastrowid, "tenant_id": tid, "email": email, "username": username,
                                        "employee_id": eid, "account_status": "Active", "password_hash": pw_hash}
        elif s.startswith("INSERT INTO tenant_memberships"):
            db.next_id += 1; self.lastrowid = db.next_id
            tid, uid, eid = p
            db.memberships[uid] = [{"id": self.lastrowid, "role": "COMPANY_ADMIN", "tenant_id": tid, "employee_id": eid}]
        elif s.startswith("INSERT INTO company_profile"):
            db.profiles.append(tuple(p))
        elif s.startswith("SELECT id, nonce, portal, tenant_slug"):
            row = db.transactions.get(p[0])
            self.result = [dict(row)] if row else []
        elif s.startswith("UPDATE oauth_login_transactions SET consumed_at"):
            for row in db.transactions.values():
                if row["id"] == p[0]:
                    row["consumed_at"] = "now"
        elif "FROM user_identities ui" in s:
            subject = p[0]
            slug = p[1] if len(p) > 1 else None
            out = []
            for ident in db.identities:
                if ident["provider_subject"] == subject and (not slug or db.tenants[ident["tenant_id"]]["slug"] == slug):
                    out.append({**db.users[ident["user_id"]], "identity_id": ident["id"]})
            self.result = out
        elif s.startswith("SELECT u.* FROM users u JOIN tenants t"):
            email = p[0]
            slug = p[1] if len(p) > 1 else None
            self.result = [dict(u) for u in db.users.values()
                           if u["email"].lower() == email and (not slug or db.tenants[u["tenant_id"]]["slug"] == slug)]
        elif s.startswith("SELECT provider_subject FROM user_identities"):
            tid, uid = p
            self.result = [{"provider_subject": i["provider_subject"]} for i in db.identities if i["tenant_id"] == tid and i["user_id"] == uid]
        elif "FROM tenant_memberships tm" in s:
            self.result = [dict(m) for m in db.memberships.get(p[0], [])]
        elif s.startswith("INSERT INTO user_identities"):
            tid, uid, subject, email = p
            db.identities.append({"id": len(db.identities) + 1, "tenant_id": tid, "user_id": uid, "provider_subject": subject, "provider_email": email})
        elif s.startswith("UPDATE user_identities"):
            pass
        elif s.startswith("INSERT INTO oauth_login_codes"):
            code_hash, uid, tid, mid, portal, ttl = p
            db.codes[code_hash] = {"code_hash": code_hash, "user_id": uid, "tenant_id": tid, "membership_id": mid, "portal": portal, "live": 1, "consumed_at": None}
        elif s.startswith("SELECT code_hash"):
            row = db.codes.get(p[0])
            self.result = [dict(row)] if row else []
        elif s.startswith("UPDATE oauth_login_codes SET consumed_at"):
            db.codes[p[0]]["consumed_at"] = "now"
        elif s.startswith("SELECT * FROM users WHERE id"):
            u = db.users.get(p[0])
            self.result = [dict(u)] if u and u["tenant_id"] == p[1] else []
        elif s.startswith("UPDATE users SET last_login"):
            pass
        elif s.startswith("SELECT first_name, last_name, profile_picture, department, employee_number FROM employees"):
            self.result = [{"first_name": "Owner", "last_name": "", "profile_picture": None, "department": "Management", "employee_number": 1}]
        else:
            raise AssertionError("unexpected SQL: " + s[:120])

    def fetchone(self):
        return self.result[0] if self.result else None

    def fetchall(self):
        return list(self.result)

    def close(self):
        pass


@pytest.fixture
def db(monkeypatch):
    fake = FakeDB()
    monkeypatch.setattr(google_auth, "get_db_connection", fake.connection)
    monkeypatch.setattr(google_auth, "write_audit", lambda *a, **k: None)
    monkeypatch.setattr(google_auth, "issue_crm_sso_token", lambda *a, **k: None)

    def fake_issue_session(cursor, user, membership_id):
        fake.sessions.append((user["id"], membership_id))
        return {"token": f"access-{user['id']}", "refresh_token": f"refresh-{user['id']}"}

    monkeypatch.setattr(google_auth, "issue_session", fake_issue_session)
    for key, value in (("GOOGLE_OIDC_ENABLED", True), ("GOOGLE_TENANT_SIGNUP_ENABLED", False),
                       ("GOOGLE_OIDC_CLIENT_ID", CLIENT), ("GOOGLE_OIDC_CLIENT_SECRET", "secret"),
                       ("GOOGLE_OIDC_REDIRECT_URI", "https://people.example.com/api/auth/google/callback"),
                       ("GOOGLE_OIDC_FRONTEND_URL", ""), ("GOOGLE_OIDC_STATE_TTL_SECONDS", 300)):
        monkeypatch.setattr(Config, key, value)
    return fake


@pytest.fixture
def client(db):
    from rate_limits import limiter
    app = Flask(__name__)
    app.config.update(TESTING=True, RATELIMIT_ENABLED=False)
    if not limiter.initialized:
        limiter.init_app(app)
    app.register_blueprint(google_auth.google_auth_bp, url_prefix="/api")
    return app.test_client()


def _start(client, portal="admin", slug=None):
    url = f"/api/auth/google/start?portal={portal}" + (f"&tenant_slug={slug}" if slug else "")
    response = client.get(url)
    assert response.status_code == 302
    query = parse_qs(urlparse(response.headers["Location"]).query)
    return query["state"][0], query["nonce"][0]


def _callback(client, monkeypatch, state, nonce, email="owner@acme.com", sub="g-1", verified=True):
    claims = {"aud": CLIENT, "iss": "https://accounts.google.com", "exp": time.time() + 300, "iat": time.time(),
              "nonce": nonce, "email_verified": verified, "sub": sub, "email": email}
    monkeypatch.setattr(google_oidc, "exchange_code", lambda *a: "id-token")
    monkeypatch.setattr(google_oidc, "verify_id_token", lambda cid, tok, n: google_oidc.validate_claims(claims, cid, n))
    return client.get(f"/api/auth/google/callback?state={state}&code=auth-code")


def _code_from(response):
    location = response.headers["Location"]
    assert "/auth/google/complete#" in location, location
    return parse_qs(location.split("#", 1)[1])["code"][0]


def _error_of(response):
    return parse_qs(urlparse(response.headers["Location"]).query).get("auth_error", [None])[0]


# ------------------------------------------------------------------ claims

@pytest.mark.parametrize("change", [
    {"aud": "someone-else"}, {"iss": "https://evil.example"}, {"nonce": "other"}, {"email_verified": False},
    {"email_verified": "true"}, {"sub": ""}, {"email": ""}, {"exp": time.time() - 3600},
])
def test_bad_claims_are_rejected(change):
    claims = {"aud": CLIENT, "iss": "accounts.google.com", "exp": time.time() + 60, "iat": time.time(),
              "nonce": "n", "email_verified": True, "sub": "1", "email": "a@b.com", **change}
    with pytest.raises(google_oidc.GoogleOidcError):
        google_oidc.validate_claims(claims, CLIENT, "n")


def test_good_claims_pass():
    claims = {"aud": CLIENT, "iss": "accounts.google.com", "exp": time.time() + 60, "iat": time.time(),
              "nonce": "n", "email_verified": True, "sub": "1", "email": "a@b.com"}
    assert google_oidc.validate_claims(claims, CLIENT, "n") is claims


def test_authorization_url_carries_state_nonce_and_openid_scope():
    url = google_oidc.authorization_url(CLIENT, "https://x/cb", "S", "N")
    q = parse_qs(urlparse(url).query)
    assert url.startswith(google_oidc.GOOGLE_AUTHORIZATION_ENDPOINT)
    assert (q["state"], q["nonce"], q["scope"], q["client_id"]) == (["S"], ["N"], ["openid email profile"], [CLIENT])


# ------------------------------------------------------------------ status / start

def test_status_reflects_configuration(client, monkeypatch):
    assert client.get("/api/auth/google/status").get_json() == {"enabled": True, "signup_enabled": False}
    monkeypatch.setattr(Config, "GOOGLE_TENANT_SIGNUP_ENABLED", True)
    assert client.get("/api/auth/google/status").get_json() == {"enabled": True, "signup_enabled": True}
    monkeypatch.setattr(Config, "GOOGLE_OIDC_ENABLED", False)
    assert client.get("/api/auth/google/status").get_json() == {"enabled": False, "signup_enabled": False}


def test_plain_http_redirect_uri_is_refused_except_localhost(client, monkeypatch):
    monkeypatch.setattr(Config, "GOOGLE_OIDC_REDIRECT_URI", "http://people.example.com/cb")
    assert google_auth.google_configured() is False
    monkeypatch.setattr(Config, "GOOGLE_OIDC_REDIRECT_URI", "http://localhost:5000/api/auth/google/callback")
    assert google_auth.google_configured() is True


def test_start_when_disabled_goes_back_to_login_with_an_error(client, monkeypatch):
    monkeypatch.setattr(Config, "GOOGLE_OIDC_ENABLED", False)
    response = client.get("/api/auth/google/start?portal=employee")
    assert response.headers["Location"].startswith("https://people.example.com/employee/login?")
    assert _error_of(response) == "google_unavailable"


def test_start_stores_only_a_hash_of_the_state(client, db):
    state, nonce = _start(client)
    assert list(db.transactions) == [_digest(state)]
    assert db.transactions[_digest(state)]["nonce"] == nonce


# ------------------------------------------------------------------ callback

def test_invited_admin_signs_in_and_gets_a_one_time_code(client, db, monkeypatch):
    db.add_user(1, "Owner@Acme.com")
    state, nonce = _start(client)
    response = _callback(client, monkeypatch, state, nonce, email="owner@acme.com")
    code = _code_from(response)
    assert "token" not in response.headers["Location"]
    assert db.identities[0]["provider_subject"] == "g-1"

    exchanged = client.post("/api/auth/google/exchange", json={"code": code})
    assert exchanged.status_code == 200
    body = exchanged.get_json()
    assert (body["token"], body["role"], body["redirect"]) == ("access-1", "Administrator", "/dashboard")
    assert db.sessions == [(1, 101)]

    again = client.post("/api/auth/google/exchange", json={"code": code})
    assert again.status_code == 400, "the code is single use"


def test_state_cannot_be_replayed(client, db, monkeypatch):
    db.add_user(1, "owner@acme.com")
    state, nonce = _start(client)
    _code_from(_callback(client, monkeypatch, state, nonce))
    replay = _callback(client, monkeypatch, state, nonce)
    assert _error_of(replay) == "google_auth_failed"


def test_unknown_state_is_rejected(client, db, monkeypatch):
    assert _error_of(_callback(client, monkeypatch, "never-issued", "n")) == "google_auth_failed"


def test_a_google_account_nobody_invited_is_refused(client, db, monkeypatch):
    state, nonce = _start(client)
    assert _error_of(_callback(client, monkeypatch, state, nonce, email="stranger@gmail.com")) == "google_account_not_invited"
    assert db.identities == [] and db.codes == {}


def test_unverified_google_email_is_refused(client, db, monkeypatch):
    db.add_user(1, "owner@acme.com")
    state, nonce = _start(client)
    assert _error_of(_callback(client, monkeypatch, state, nonce, verified=False)) == "google_auth_failed"
    assert db.identities == []


def test_suspended_account_is_refused(client, db, monkeypatch):
    db.add_user(1, "owner@acme.com", status="Suspended")
    state, nonce = _start(client)
    assert _error_of(_callback(client, monkeypatch, state, nonce)) == "account_inactive"


def test_employee_cannot_enter_through_the_admin_portal(client, db, monkeypatch):
    db.add_user(2, "staff@acme.com", role="EMPLOYEE")
    state, nonce = _start(client, portal="admin")
    assert _error_of(_callback(client, monkeypatch, state, nonce, email="staff@acme.com")) == "wrong_portal"
    state, nonce = _start(client, portal="employee")
    code = _code_from(_callback(client, monkeypatch, state, nonce, email="staff@acme.com", sub="g-2"))
    body = client.post("/api/auth/google/exchange", json={"code": code}).get_json()
    assert (body["role"], body["redirect"]) == ("Employee", "/employee/dashboard")


def test_same_email_in_two_workspaces_needs_the_workspace(client, db, monkeypatch):
    db.add_user(1, "shared@x.com", tenant_id=1)
    db.add_user(2, "shared@x.com", tenant_id=2)
    state, nonce = _start(client)
    assert _error_of(_callback(client, monkeypatch, state, nonce, email="shared@x.com")) == "tenant_required"
    state, nonce = _start(client, slug="globex")
    code = _code_from(_callback(client, monkeypatch, state, nonce, email="shared@x.com"))
    assert client.post("/api/auth/google/exchange", json={"code": code}).get_json()["user"]["id"] == 2


def test_a_different_google_account_cannot_take_over_a_linked_user(client, db, monkeypatch):
    db.add_user(1, "owner@acme.com")
    state, nonce = _start(client)
    _code_from(_callback(client, monkeypatch, state, nonce, sub="g-original"))
    state, nonce = _start(client)
    assert _error_of(_callback(client, monkeypatch, state, nonce, sub="g-intruder")) == "google_identity_conflict"


def test_linked_account_whose_email_changed_is_refused(client, db, monkeypatch):
    db.add_user(1, "owner@acme.com")
    state, nonce = _start(client)
    _code_from(_callback(client, monkeypatch, state, nonce, sub="g-1"))
    state, nonce = _start(client)
    assert _error_of(_callback(client, monkeypatch, state, nonce, email="new@acme.com", sub="g-1")) == "google_identity_conflict"


def test_provider_failure_is_a_clean_error(client, db, monkeypatch):
    db.add_user(1, "owner@acme.com")
    state, nonce = _start(client)

    def boom(*a):
        raise google_oidc.GoogleOidcError("down")

    monkeypatch.setattr(google_oidc, "exchange_code", boom)
    response = client.get(f"/api/auth/google/callback?state={state}&code=x")
    assert _error_of(response) == "google_auth_failed"


def test_user_cancelling_at_google(client, db):
    state, _ = _start(client, portal="employee")
    response = client.get(f"/api/auth/google/callback?state={state}&error=access_denied")
    assert response.headers["Location"].startswith("https://people.example.com/employee/login?")
    assert _error_of(response) == "google_cancelled"


# ------------------------------------------------------------------ exchange

def test_exchange_rejects_junk_and_expired_codes(client, db):
    assert client.post("/api/auth/google/exchange", json={}).status_code == 400
    assert client.post("/api/auth/google/exchange", json={"code": "x" * 500}).status_code == 400
    db.codes[_digest("old")] = {"code_hash": _digest("old"), "user_id": 1, "tenant_id": 1, "membership_id": 101,
                                "portal": "admin", "live": 0, "consumed_at": None}
    assert client.post("/api/auth/google/exchange", json={"code": "old"}).status_code == 400


def test_exchange_refuses_an_account_suspended_after_the_callback(client, db, monkeypatch):
    db.add_user(1, "owner@acme.com")
    state, nonce = _start(client)
    code = _code_from(_callback(client, monkeypatch, state, nonce))
    db.users[1]["account_status"] = "Suspended"
    assert client.post("/api/auth/google/exchange", json={"code": code}).status_code == 403
    assert db.sessions == []


# ------------------------------------------------------------------ wired into the real app

def test_google_routes_are_public_and_everything_else_still_needs_a_token():
    """Regression: the global JWT middleware answered 401 NO_TOKEN on the Google
    routes on the test server, because they were missing from PUBLIC_ROUTES."""
    from middleware.auth import is_public

    def public(method, path):
        with Flask(__name__).test_request_context(path, method=method):
            return is_public(method, path)

    for method, path in (("GET", "/api/auth/google/status"), ("GET", "/api/auth/google/start"),
                         ("GET", "/api/auth/google/callback"), ("POST", "/api/auth/google/exchange")):
        assert public(method, path), path
    assert not public("POST", "/api/auth/google/status")
    assert not public("GET", "/api/auth/google/exchange")
    assert not public("GET", "/api/employees")


def test_the_real_app_serves_the_status_route_without_a_token(monkeypatch):
    import app as people_app
    monkeypatch.setattr(Config, "GOOGLE_OIDC_ENABLED", False)
    response = people_app.app.test_client().get("/api/auth/google/status")
    assert response.status_code == 200
    assert response.get_json() == {"enabled": False, "signup_enabled": False}



# ------------------------------------------------------------------ new-company signup

@pytest.fixture
def signup_on(monkeypatch):
    monkeypatch.setattr(Config, "GOOGLE_TENANT_SIGNUP_ENABLED", True)
    monkeypatch.setattr("services.password_policy.hash_password", lambda raw: "hashed")


def _signup_start(client, company="Acme Robotics Pvt Ltd"):
    response = client.get("/api/auth/google/signup/start", query_string={"company": company})
    assert response.status_code == 302
    query = parse_qs(urlparse(response.headers["Location"]).query)
    return query["state"][0], query["nonce"][0]


def test_signup_is_off_by_default(client, db):
    response = client.get("/api/auth/google/signup/start?company=Acme")
    assert response.headers["Location"].startswith("https://people.example.com/signup?")
    assert _error_of(response) == "signup_unavailable"


@pytest.mark.parametrize("name", ["", "A", "   ", "x" * 121, "<script>", "!!!"])
def test_bad_company_names_are_refused(client, db, signup_on, name):
    response = client.get("/api/auth/google/signup/start", query_string={"company": name})
    assert _error_of(response) == "company_name_invalid"
    assert db.transactions == {}


def test_a_new_company_owner_gets_a_fresh_workspace_and_is_signed_in(client, db, signup_on, monkeypatch):
    db.add_user(1, "admin@digidara.com")          # an existing tenant's data must stay untouched
    state, nonce = _signup_start(client)
    response = _callback(client, monkeypatch, state, nonce, email="Founder@AcmeRobotics.com", sub="g-founder")
    assert "new=1" in response.headers["Location"]
    code = _code_from(response)

    new_tenant = [t for t in db.tenants.values() if t["slug"] == "acme-robotics-pvt-ltd"]
    assert new_tenant and new_tenant[0]["name"] == "Acme Robotics Pvt Ltd"
    tid = new_tenant[0]["id"]
    owner = [u for u in db.users.values() if u["email"] == "founder@acmerobotics.com"][0]
    assert owner["tenant_id"] == tid and owner["password_hash"] == "hashed"
    assert db.memberships[owner["id"]][0]["role"] == "COMPANY_ADMIN"
    assert db.identities[-1]["provider_subject"] == "g-founder" and db.identities[-1]["tenant_id"] == tid
    assert db.departments == [(tid, db.departments[0][1])]
    assert db.profiles == [(tid, "Acme Robotics Pvt Ltd")]

    body = client.post("/api/auth/google/exchange", json={"code": code}).get_json()
    assert (body["role"], body["redirect"], body["user"]["id"]) == ("Administrator", "/dashboard", owner["id"])


def test_existing_people_user_cannot_sign_up_again(client, db, signup_on, monkeypatch):
    db.add_user(1, "owner@acme.com")
    state, nonce = _signup_start(client)
    response = _callback(client, monkeypatch, state, nonce, email="owner@acme.com")
    assert _error_of(response) == "account_exists"
    assert [t["slug"] for t in db.tenants.values()] == ["acme", "globex"]


def test_an_already_linked_google_account_cannot_sign_up_again(client, db, signup_on, monkeypatch):
    state, nonce = _signup_start(client, "First Co")
    _code_from(_callback(client, monkeypatch, state, nonce, email="a@first.co", sub="g-same"))
    state, nonce = _signup_start(client, "Second Co")
    assert _error_of(_callback(client, monkeypatch, state, nonce, email="other@second.co", sub="g-same")) == "account_exists"


def test_workspace_ids_are_unique_and_never_reserved(client, db, signup_on, monkeypatch):
    state, nonce = _signup_start(client, "Acme")        # "acme" already exists in the fake DB
    _code_from(_callback(client, monkeypatch, state, nonce, email="x@one.com", sub="g-x"))
    state, nonce = _signup_start(client, "DigiDARA")     # reserved
    _code_from(_callback(client, monkeypatch, state, nonce, email="y@two.com", sub="g-y"))
    slugs = [t["slug"] for t in db.tenants.values()]
    assert "acme-2" in slugs and "digidara-2" in slugs and "digidara" not in slugs


def test_signup_state_cannot_be_used_to_sign_in_elsewhere(client, db, signup_on, monkeypatch):
    state, nonce = _signup_start(client)
    _code_from(_callback(client, monkeypatch, state, nonce, email="f@new.co", sub="g-f"))
    assert _error_of(_callback(client, monkeypatch, state, nonce, email="f@new.co", sub="g-f")) == "google_auth_failed"


def test_signup_turned_off_between_start_and_callback(client, db, signup_on, monkeypatch):
    state, nonce = _signup_start(client)
    monkeypatch.setattr(Config, "GOOGLE_TENANT_SIGNUP_ENABLED", False)
    assert _error_of(_callback(client, monkeypatch, state, nonce, email="f@new.co")) == "signup_unavailable"


def test_signup_start_is_a_public_route():
    from middleware.auth import is_public
    with Flask(__name__).test_request_context("/api/auth/google/signup/start"):
        assert is_public("GET", "/api/auth/google/signup/start")
