"""Multi-tenant identity API tests (no live database required).

Covers the tenant-aware identity flows introduced with migration 015:
workspace disambiguation when one email exists in several tenants, slug-scoped
resolution, per-workspace duplicate handling during onboarding, credential
assignment, employee identity updates, and the password-reset challenge path.

A statement-dispatching fake database reproduces the exact SQL these routes and
services issue, so every test asserts the HTTP outcome *and* the tenant scoping
of the statements that produced it. Unknown statements fail the test, which
keeps the fake honest when the routes change.
"""
import bcrypt

from flask import Flask, g

from routes.auth import auth_bp
from routes.employees import employees_bp
from services.mail_service import MailService
from services.password_reset import code_digest


PASSWORD = "Tenant-Test-Password!"
HASH = bcrypt.hashpw(PASSWORD.encode(), bcrypt.gensalt(rounds=4)).decode()
EXPIRES = "2026-10-01 00:00:00"

SHARED_EMAIL = "john@company.com"
CHALLENGE = "c" * 64
RESET_CODE = "123456"


def identity(user_id, tenant_id, tenant_slug, email, username, employee_id,
             role="Employee", account_status="Active"):
    return {"id": user_id, "tenant_id": tenant_id, "tenant_slug": tenant_slug,
            "email": email, "username": username, "employee_id": employee_id,
            "password_hash": HASH, "account_status": account_status, "role": role}


class IdentityCursor:
    """Dispatches each statement to the scenario held by ``FakeIdentityDB``."""

    def __init__(self, db):
        self.db = db
        self.executed = []
        self.lastrowid = None
        self.rowcount = 0
        self._result = ("one", None, None)

    def execute(self, sql, params=None):
        self.executed.append((sql, tuple(params or ())))
        self.lastrowid = None
        self.rowcount = 0
        normalized = " ".join(str(sql).split()).lower()
        self._result = self.db.resolve(normalized, tuple(params or ()))
        if self._result[0] == "write":
            self.lastrowid = self._result[2]
            self.rowcount = self._result[2] or 0
        return None

    def fetchone(self):
        kind, rows, _ = self._result
        if kind == "many":
            return rows[0] if rows else None
        return rows

    def fetchall(self):
        kind, rows, _ = self._result
        if kind == "many":
            return rows
        return [] if rows is None else [rows]

    def close(self):
        pass


class FakeConnection:
    def __init__(self, db):
        self.cursor_instance = IdentityCursor(db)
        self.commits = 0

    def cursor(self, dictionary=False):
        return self.cursor_instance

    def commit(self):
        self.commits += 1

    def rollback(self):
        pass

    def close(self):
        pass


class FakeIdentityDB:
    """Scenario-backed fake: identity rows per tenant plus memberships/employees."""

    def __init__(self, identities=(), tenants=None, memberships=None,
                 employees=None, profiles=None, reset_rows=()):
        self.identities = [dict(row) for row in identities]
        self.tenants = dict(tenants or {})
        self.memberships = [dict(row) for row in memberships or []]
        self.employees = [dict(row) for row in employees or []]
        self.profiles = dict(profiles or {})
        self.reset_rows = [dict(row) for row in reset_rows]
        self.created_employees = []
        self.created_users = []
        self.employee_updates = []
        self.user_updates = []
        self.session_revocations = []
        self.password_changes = []
        self._next_id = 900
        self.connection = FakeConnection(self)

    # ── scenario helpers ────────────────────────────────────────────────────
    @staticmethod
    def tenant_name(tenant_id):
        return "Tenant %s" % tenant_id

    def matches(self, params, tenant_id=None):
        identifier = str(params[0]).strip() if params else ""
        found = []
        for row in self.identities:
            if tenant_id is not None and row["tenant_id"] != tenant_id:
                continue
            if (row["email"].lower() == identifier.lower()
                    or row["username"].lower() == identifier.lower()):
                found.append(row)
            elif identifier.isdigit() and row["employee_id"] == int(identifier):
                found.append(row)
        return sorted(found, key=lambda row: row["id"])

    def statements(self):
        return [sql for sql, _ in self.connection.cursor_instance.executed]

    def params_for(self, needle):
        needle = needle.lower()
        for sql, params in self.connection.cursor_instance.executed:
            if needle in " ".join(str(sql).split()).lower():
                return params
        return None

    # ── statement dispatch (mirrors the real SQL; order matters) ────────────
    def resolve(self, sql, p):
        # Login: slug-scoped identity lock (must precede the generic join rule).
        if "select u.* from users u join tenants t on t.id = u.tenant_id where t.slug" in sql:
            tenant_id = self.tenants.get(str(p[0]).lower())
            found = self.matches(p[1:], tenant_id) if tenant_id else []
            return "one", (dict(found[0]) if found else None), None
        # Login: workspace listing for the 409 disambiguation response.
        if "select t.name, t.slug from users u join tenants t on t.id = u.tenant_id" in sql:
            return "many", [{"name": self.tenant_name(row["tenant_id"]),
                             "slug": row["tenant_slug"]} for row in self.matches(p)], None
        # Employee update: in-workspace identity collision probe.
        if "select u.id from users u where u.tenant_id = %s and u.employee_id <> %s" in sql:
            tenant_id, employee_id = p[0], p[1]
            email, username = str(p[2]).lower(), str(p[3]).lower()
            for row in self.identities:
                if row["tenant_id"] != tenant_id or row["employee_id"] == employee_id:
                    continue
                if (email and row["email"].lower() == email) or (username and row["username"].lower() == username):
                    return "one", {"id": row["id"]}, None
            return "one", None, None
        # Login: ambiguity probe (tenant-agnostic by design, ids only).
        if "select u.id from users u where" in sql:
            return "many", [{"id": row["id"]} for row in self.matches(p)], None
        # Login: single-identity lock (no slug supplied).
        if "select u.* from users u where" in sql:
            found = self.matches(p)
            return "one", (dict(found[0]) if found else None), None
        # Login: active memberships (mirrors the employee-exists EXISTS clause).
        if "from tenant_memberships tm join tenants t on t.id=tm.tenant_id where tm.user_id=%s" in sql:
            rows = []
            for m in self.memberships:
                if m["user_id"] != p[0] or m["status"] != "ACTIVE":
                    continue
                if m["employee_id"] is not None:
                    emp = next((e for e in self.employees
                                if e["id"] == m["employee_id"] and e["tenant_id"] == m["tenant_id"]), None)
                    if emp is None or emp.get("status") != "Active":
                        continue
                rows.append({"id": m["id"], "role": m["role"], "tenant_id": m["tenant_id"],
                             "employee_id": m["employee_id"], "tenant_status": "ACTIVE"})
            return "many", rows, None
        return self._resolve_session_and_onboarding(sql, p)

    # ── session issuance, audit, and onboarding statements ──────────────────
    def _resolve_session_and_onboarding(self, sql, p):
        if "interval 7 day) as expires_at" in sql:
            return "one", {"expires_at": EXPIRES}, None
        if sql.startswith("insert into refresh_tokens"):
            return "write", None, self._new_id()
        if "update users set last_login" in sql:
            return "write", None, 1
        if "select first_name, last_name, profile_picture, department, employee_number from employees where id" in sql:
            emp = next((e for e in self.employees if e["id"] == p[0]), None)
            if emp is None:
                return "one", None, None
            return "one", {"first_name": emp["first_name"], "last_name": emp["last_name"],
                           "profile_picture": None, "department": emp.get("department"),
                           "employee_number": emp.get("employee_number", emp["id"])}, None
        # Audit trail (login failures, employee create/update success).
        if sql.startswith("insert into audit_events"):
            return "write", None, self._new_id()
        # Onboarding: per-workspace uniqueness probes before provisioning.
        if "select id from users where tenant_id=%s and (email=%s or username=%s)" in sql:
            row = next((i for i in self.identities
                        if i["tenant_id"] == p[0]
                        and (i["email"].lower() == str(p[1]).lower()
                             or i["username"].lower() == str(p[2]).lower())), None)
            return "one", ({"id": row["id"]} if row else None), None
        if "select id from employees where tenant_id=%s and email=%s" in sql:
            row = next((e for e in self.employees
                        if e["tenant_id"] == p[0] and str(e["email"]).lower() == str(p[1]).lower()), None)
            return "one", ({"id": row["id"]} if row else None), None
        if "select id from tenants where id=%s for update" in sql:
            exists = p[0] in self.tenants.values()
            return "one", ({"id": p[0]} if exists else None), None
        if "select coalesce(max(employee_number), 0) + 1 as employee_number" in sql:
            numbers = [e.get("employee_number", index + 1)
                       for index, e in enumerate(self.employees)
                       if e["tenant_id"] == p[0]]
            return "one", {"employee_number": max(numbers, default=0) + 1}, None
        if "select id,name from departments where tenant_id=%s and lower(name)=lower(%s)" in sql:
            return "one", {"id": 7, "name": str(p[1]).title()}, None
        if sql.startswith("insert into employees"):
            employee_id = self._new_id()
            columns = ("tenant_id", "first_name", "last_name", "email", "phone", "department",
                       "department_id", "designation", "basic_salary", "status", "joining_date",
                       "hra", "allowances", "deductions", "employment_type", "employee_number")
            row = dict(zip(columns, p[:len(columns)]))
            row["id"] = employee_id
            row["designation"] = row.get("designation") or "Employee"
            row["department"] = row.get("department") or "General"
            self.employees.append(row)
            self.created_employees.append(p)
            return "write", None, employee_id
        if sql.startswith("insert into users"):
            self.created_users.append(p)
            return "write", None, self._new_id()
        if sql.startswith("insert into employee_credentials"):
            return "write", None, self._new_id()
        if sql.startswith("insert into tenant_memberships"):
            return "write", None, self._new_id()
        if sql.startswith("insert into account_activation_tokens"):
            return "write", None, self._new_id()
        return self._resolve_employee_and_reset(sql, p)

    # ── employee mutations and password-reset challenge statements ──────────
    def _resolve_employee_and_reset(self, sql, p):
        # Employee PUT: tenant-scoped target resolution (user + membership).
        if "select u.id as user_id, tm.role as tenant_role" in sql:
            emp = next((e for e in self.employees
                        if e["id"] == p[0] and e["tenant_id"] == p[1]), None)
            if emp is None:
                return "one", None, None
            user = next((i for i in self.identities
                         if i["employee_id"] == p[0] and i["tenant_id"] == p[1]), None)
            membership = next((m for m in self.memberships
                               if m["employee_id"] == p[0] and m["tenant_id"] == p[1]), None)
            return "one", {"user_id": user["id"] if user else None,
                           "tenant_role": membership["role"] if membership else None}, None
        if sql.startswith("update employees set") and "where id=%s and tenant_id=%s" in sql:
            self.employee_updates.append(p)
            return "write", None, 1
        if sql.startswith("update users u join tenant_memberships tm"):
            self.user_updates.append(p)
            return "write", None, 1
        if sql.startswith("update refresh_tokens set revoked_at"):
            self.session_revocations.append(p)
            return "write", None, 1
        if sql.startswith("update employee_credentials ec join users u"):
            return "write", None, 1
        if "select id from employees where id=%s and tenant_id=%s" in sql:
            row = next((e for e in self.employees
                        if e["id"] == p[0] and e["tenant_id"] == p[1]), None)
            return "one", ({"id": row["id"]} if row else None), None
        if "select * from employees where id" in sql and "and tenant_id=%s" in sql:
            emp = next((e for e in self.employees
                        if e["id"] == p[0] and e["tenant_id"] == p[1]), None)
            return "one", (dict(emp) if emp else None), None
        # Password reset: slug-scoped identity resolution.
        if "from users where lower(email)=%s and tenant_id=(select id from tenants where slug=%s)" in sql:
            tenant_id = self.tenants.get(str(p[1]).lower())
            row = next((i for i in self.identities
                        if i["tenant_id"] == tenant_id and i["email"].lower() == str(p[0]).lower()), None)
            return "one", (self._reset_view(row) if row else None), None
        # Password reset: workspace listing when the email is shared.
        if "select u.id, t.name as tenant_name" in sql:
            rows = [{"id": i["id"], "tenant_name": self.tenant_name(i["tenant_id"]),
                     "tenant_slug": i["tenant_slug"]}
                    for i in self.identities if i["email"].lower() == str(p[0]).lower()]
            return "many", sorted(rows, key=lambda r: r["id"]), None
        if "select id, email, employee_id, account_status from users where lower(email)=%s" in sql:
            rows = [i for i in self.identities if i["email"].lower() == str(p[0]).lower()]
            return "one", (self._reset_view(rows[0]) if rows else None), None
        if "update password_resets set used=true where user_id=%s and used=false" in sql:
            for record in self.reset_rows:
                if record["user_id"] == p[0] and not record["used"]:
                    record["used"] = True
            return "write", None, 1
        if "insert into password_resets" in sql:
            record = {"id": self._new_id(), "user_id": p[0], "token": p[1],
                      "challenge_id": p[2], "attempts": 0, "used": False, "unexpired": 1}
            self.reset_rows.append(record)
            return "write", None, record["id"]
        if "update password_resets set used=true where challenge_id=%s" in sql:
            for record in self.reset_rows:
                if record["challenge_id"] == p[0]:
                    record["used"] = True
            return "write", None, 1
        if "from password_resets where user_id=%s and challenge_id=%s for update" in sql:
            record = next((r for r in self.reset_rows
                           if r["user_id"] == p[0] and r["challenge_id"] == p[1]), None)
            return "one", (dict(record) if record else None), None
        if "update password_resets set attempts=attempts+1 where id=%s" in sql:
            for record in self.reset_rows:
                if record["id"] == p[0]:
                    record["attempts"] += 1
            return "write", None, 1
        if "update password_resets set used=true where id=%s and used=false and attempts<%s" in sql:
            for record in self.reset_rows:
                if record["id"] == p[0] and not record["used"] and record["attempts"] < p[1]:
                    record["used"] = True
                    return "write", None, 1
            return "write", None, 0
        if "update users set password_hash=%s, password_set_at=current_timestamp where id=%s" in sql:
            self.password_changes.append(p)
            return "write", None, 1
        if "update employee_credentials set password=%s where employee_id=%s" in sql:
            return "write", None, 1
        if sql.startswith("delete from refresh_tokens where user_id=%s"):
            return "write", None, 1
        raise AssertionError("Unhandled SQL in identity fake: %r" % sql)

    @staticmethod
    def _reset_view(row):
        return {key: row[key] for key in ("id", "email", "employee_id", "account_status")}

    def _new_id(self):
        self._next_id += 1
        return self._next_id


def make_auth_client(db, perms=frozenset({"*"})):
    app = Flask(__name__)

    @app.before_request
    def set_context():
        g.tenant_id = 1
        g.user_id = 3
        g.user_role = "COMPANY_ADMIN"
        g.employee_id = 103
        g.permissions = perms

    app.register_blueprint(auth_bp, url_prefix="/api")
    return app.test_client()


def make_employees_client(db, perms=frozenset({"*"}), tenant_id=1):
    app = Flask(__name__)

    @app.before_request
    def set_context():
        g.tenant_id = tenant_id
        g.user_id = 3
        g.user_role = "COMPANY_ADMIN"
        g.employee_id = 103
        g.permissions = perms

    app.register_blueprint(employees_bp, url_prefix="/api/employees")
    return app.test_client()


def wire(monkeypatch, db):
    """Point every database entry point at the fake, audit and delivery included."""
    from routes import auth as auth_routes
    from routes import employees as employee_routes
    from services import audit_service, password_reset
    for module in (auth_routes, employee_routes, password_reset, audit_service):
        monkeypatch.setattr(module, "get_db_connection", lambda: db.connection)
    return db


SHARED_EMAIL = "john@company.com"


def two_tenant_db():
    """The SaaS onboarding case: the same identity in two workspaces."""
    identities = [
        identity(1, 1, "tenant-a", SHARED_EMAIL, "john.a", 101, role="Admin"),
        identity(2, 2, "tenant-b", SHARED_EMAIL, "john.b", 201, role="Employee"),
        # Exists only in tenant B: tenant A must be able to onboard this address.
        identity(3, 2, "tenant-b", "dup@company.com", "dup.b", 202, role="Employee"),
        # Already inside tenant A: in-workspace duplicates must stay blocked.
        identity(4, 1, "tenant-a", "taken@company.com", "taken.a", 104, role="Employee"),
    ]
    memberships = [
        {"id": 10, "user_id": 1, "tenant_id": 1, "employee_id": 101,
         "role": "COMPANY_ADMIN", "status": "ACTIVE"},
        {"id": 11, "user_id": 2, "tenant_id": 2, "employee_id": 201,
         "role": "HR_ADMIN", "status": "ACTIVE"},
    ]
    employees = [
        {"id": 101, "tenant_id": 1, "first_name": "John", "last_name": "A",
         "email": SHARED_EMAIL, "phone": None, "department": "Support",
         "designation": "Engineer", "joining_date": None, "status": "Active",
         "basic_salary": 1000},
        {"id": 201, "tenant_id": 2, "first_name": "John", "last_name": "B",
         "email": SHARED_EMAIL, "phone": None, "department": "Support",
         "designation": "Engineer", "joining_date": None, "status": "Active",
         "basic_salary": 1000},
        {"id": 104, "tenant_id": 1, "first_name": "Taken", "last_name": "Worker",
         "email": "taken@company.com", "phone": None, "department": "Support",
         "designation": "Engineer", "joining_date": None, "status": "Active",
         "basic_salary": 1000},
    ]
    profiles = {101: {"first_name": "John", "last_name": "A",
                      "profile_picture": None, "department": "Support"},
                201: {"first_name": "John", "last_name": "B",
                      "profile_picture": None, "department": "Support"}}
    return FakeIdentityDB(identities, {"tenant-a": 1, "tenant-b": 2},
                          memberships, employees, profiles)


# ── Login: one identity in several tenants ──────────────────────────────────
def test_login_with_shared_email_requires_workspace_selection(monkeypatch):
    db = wire(monkeypatch, two_tenant_db())
    response = make_auth_client(db).post("/api/login",
                                         json={"email": SHARED_EMAIL, "password": PASSWORD})
    assert response.status_code == 409
    body = response.get_json()
    assert body["code"] == "TENANT_REQUIRED"
    assert body["workspaces"] == [{"name": "Tenant 1", "slug": "tenant-a"},
                                  {"name": "Tenant 2", "slug": "tenant-b"}]


def test_login_disambiguation_leaks_no_credentials(monkeypatch):
    db = wire(monkeypatch, two_tenant_db())
    response = make_auth_client(db).post("/api/login",
                                         json={"email": SHARED_EMAIL, "password": PASSWORD})
    assert set(response.get_json()) == {"success", "error", "code", "workspaces"}
    assert HASH not in response.get_data(as_text=True)
    assert "refresh_token" not in response.get_data(as_text=True)
    # Identification precedes disambiguation, so it intentionally selects only
    # the user id: the workspace is not known until the client answers.
    first = db.statements()[0]
    assert first.lower().startswith("select u.id from users u where")
    assert "tenant_id" not in first


def test_login_with_workspace_slug_selects_that_tenants_identity(monkeypatch):
    db = wire(monkeypatch, two_tenant_db())
    response = make_auth_client(db).post(
        "/api/login", json={"email": SHARED_EMAIL, "password": PASSWORD, "tenant_slug": "tenant-b"})
    assert response.status_code == 200
    body = response.get_json()
    assert body["user"]["id"] == 2
    assert body["user"]["employee_id"] == 201
    assert body["role"] == "Administrator"
    assert body["token"] and body["refresh_token"]
    scoped = db.params_for("join tenants t on t.id = u.tenant_id")
    assert scoped[:2] == ("tenant-b", SHARED_EMAIL)


def test_login_workspace_slug_is_case_insensitive(monkeypatch):
    db = wire(monkeypatch, two_tenant_db())
    response = make_auth_client(db).post(
        "/api/login", json={"email": SHARED_EMAIL, "password": PASSWORD, "tenant_slug": "TENANT-B"})
    assert response.status_code == 200
    assert response.get_json()["user"]["id"] == 2


def test_login_workspace_slug_may_be_absent(monkeypatch):
    db = wire(monkeypatch, two_tenant_db())
    client = make_auth_client(db)
    first = client.post("/api/login", json={"email": SHARED_EMAIL, "password": PASSWORD,
                                            "tenant_slug": ""})
    assert first.status_code == 409
    assert first.get_json()["code"] == "TENANT_REQUIRED"


def test_login_unknown_workspace_slug_is_rejected_generically(monkeypatch):
    db = wire(monkeypatch, two_tenant_db())
    response = make_auth_client(db).post(
        "/api/login", json={"email": SHARED_EMAIL, "password": PASSWORD, "tenant_slug": "tenant-zz"})
    assert response.status_code == 401
    assert response.get_json()["error"] == "Invalid credentials. Please try again."


def test_login_wrong_password_is_rejected_in_either_tenant(monkeypatch):
    db = wire(monkeypatch, two_tenant_db())
    client = make_auth_client(db)
    for slug in ("tenant-a", "tenant-b"):
        response = client.post("/api/login", json={"email": SHARED_EMAIL,
                                                   "password": "Wrong-Password!", "tenant_slug": slug})
        assert response.status_code == 401, slug


def test_login_resolves_each_tenants_own_employee_record(monkeypatch):
    db = wire(monkeypatch, two_tenant_db())
    client = make_auth_client(db)
    for slug, user_id, employee_id in (("tenant-a", 1, 101), ("tenant-b", 2, 201)):
        body = client.post("/api/login", json={"email": SHARED_EMAIL, "password": PASSWORD,
                                               "tenant_slug": slug}).get_json()
        assert (body["user"]["id"], body["user"]["employee_id"]) == (user_id, employee_id)
        assert body["user"]["name"] in ("John A", "John B")


def test_login_single_identity_keeps_previous_behavior(monkeypatch):
    db = FakeIdentityDB(
        [identity(1, 1, "tenant-a", SHARED_EMAIL, "john.a", 101, role="Admin")],
        {"tenant-a": 1},
        [{"id": 10, "user_id": 1, "tenant_id": 1, "employee_id": 101,
          "role": "COMPANY_ADMIN", "status": "ACTIVE"}],
        [{"id": 101, "tenant_id": 1, "first_name": "John", "last_name": "A",
          "email": SHARED_EMAIL, "phone": None, "department": "Support",
          "designation": "Engineer", "joining_date": None, "status": "Active",
          "basic_salary": 1000}],
        {101: {"first_name": "John", "last_name": "A",
               "profile_picture": None, "department": "Support"}})
    wire(monkeypatch, db)
    body = make_auth_client(db).post(
        "/api/login", json={"email": SHARED_EMAIL, "password": PASSWORD}).get_json()
    assert "workspaces" not in body
    assert body["user"]["name"] == "John A"
    assert body["redirect"] == "/dashboard"


# ── Credential assignment: uniqueness is per workspace ──────────────────────
def test_credential_assignment_allows_email_used_by_another_tenant(monkeypatch):
    db = wire(monkeypatch, two_tenant_db())
    response = make_auth_client(db).post("/api/assign-credentials", json={
        "name": "Dup Worker", "email": "dup@company.com", "username": "dup.a",
        "password": PASSWORD, "department": "Support"})
    assert response.status_code == 201
    body = response.get_json()
    assert body["email"] == "dup@company.com"
    # Both probes are workspace-scoped and both found nothing in tenant 1.
    users_probe = db.params_for("select id from users where tenant_id=%s and (email=%s")
    employees_probe = db.params_for("select id from employees where tenant_id=%s and email=%s")
    assert users_probe == (1, "dup@company.com", "dup.a")
    assert employees_probe == (1, "dup@company.com")
    # Provisioned rows inherit the server-side acting tenant.
    assert db.created_employees[0][0] == 1
    assert db.created_users[0][0] == 1
    assert db.created_users[0][1] == body["employee_id"]
    assert db.created_users[0][3] == "dup@company.com"


def test_credential_assignment_blocks_email_used_inside_the_workspace(monkeypatch):
    db = wire(monkeypatch, two_tenant_db())
    response = make_auth_client(db).post("/api/assign-credentials", json={
        "name": "Dup Worker", "email": "john@company.com", "username": "fresh.a",
        "password": PASSWORD, "department": "Support"})
    assert response.status_code == 400
    assert "already exists in this workspace" in response.get_json()["error"]
    assert db.created_employees == [] and db.created_users == []


def test_credential_assignment_blocks_username_used_inside_the_workspace(monkeypatch):
    db = wire(monkeypatch, two_tenant_db())
    response = make_auth_client(db).post("/api/assign-credentials", json={
        "name": "Fresh Worker", "email": "fresh@company.com", "username": "john.a",
        "password": PASSWORD, "department": "Support"})
    assert response.status_code == 400
    assert "already exists in this workspace" in response.get_json()["error"]
    assert db.created_employees == [] and db.created_users == []


# ── Employee update: identity changes stay tenant-scoped ────────────────────
def test_employee_update_allows_email_used_by_another_tenant(monkeypatch):
    db = wire(monkeypatch, two_tenant_db())
    response = make_employees_client(db).put("/api/employees/101",
                                             json={"email": "dup@company.com"})
    assert response.status_code == 200
    assert response.get_json()["success"] is True
    # Collision probe runs inside the acting tenant only; dup@company.com
    # lives in tenant 2, so the change is allowed.
    probe = db.params_for("u.employee_id <> %s")
    assert probe == (1, 101, "dup@company.com", "")
    # Both writes are pinned to the acting tenant.
    assert db.employee_updates == [("dup@company.com", 101, 1)]
    assert db.user_updates == [("dup@company.com", 101, 1)]
    # Identity change revokes the affected user's sessions.
    assert db.session_revocations == [(1,)]


def test_employee_update_blocks_email_used_in_the_same_workspace(monkeypatch):
    db = wire(monkeypatch, two_tenant_db())
    response = make_employees_client(db).put("/api/employees/101",
                                             json={"email": "taken@company.com"})
    assert response.status_code == 409
    assert "already in use in this workspace" in response.get_json()["message"]
    assert db.employee_updates == [] and db.user_updates == []


def test_employee_update_cannot_reach_another_tenants_employee(monkeypatch):
    db = wire(monkeypatch, two_tenant_db())
    # Employee 201 exists, but only in tenant 2; acting tenant is 1.
    response = make_employees_client(db).put("/api/employees/201",
                                             json={"email": "moved@company.com"})
    assert response.status_code == 404
    assert db.employee_updates == [] and db.user_updates == []


# ── Employee creation: rows inherit the server-side tenant context ──────────
def test_employee_creation_records_the_acting_tenant(monkeypatch):
    db = wire(monkeypatch, two_tenant_db())
    sent = []
    monkeypatch.setattr(MailService, "send_activation_email",
                        staticmethod(lambda email, url: sent.append(email) or True))
    response = make_employees_client(db).post("/api/employees", json={
        "firstName": "Dup", "lastName": "Worker", "email": "dup@company.com",
        "department": "Support"})
    assert response.status_code == 201
    body = response.get_json()
    assert body["data"]["email"] == "dup@company.com"
    assert db.created_employees[0][0] == 1
    assert db.created_employees[0][3] == "dup@company.com"
    assert db.created_users[0][0] == 1
    assert sent == ["dup@company.com"]


# ── Password reset: workspace-scoped challenge issuance ─────────────────────
def test_forgot_password_with_shared_email_asks_for_workspace(monkeypatch):
    db = wire(monkeypatch, two_tenant_db())
    sent = []
    monkeypatch.setattr(MailService, "send_otp_email",
                        staticmethod(lambda email, code: sent.append(email) or True))
    body = make_auth_client(db).post("/api/forgot-password",
                                     json={"email": SHARED_EMAIL}).get_json()
    assert body["success"] is True
    assert body["message"] == "If the account is eligible, a reset code will be emailed."
    assert body["tenant_required"] is True
    assert body["workspaces"] == [{"name": "Tenant 1", "slug": "tenant-a"},
                                  {"name": "Tenant 2", "slug": "tenant-b"}]
    # No workspace selected: no challenge may be issued, no email sent.
    assert sent == [] and db.reset_rows == []


def test_forgot_password_with_slug_issues_challenge_for_that_tenant_only(monkeypatch):
    db = wire(monkeypatch, two_tenant_db())
    sent = []
    monkeypatch.setattr(MailService, "send_otp_email",
                        staticmethod(lambda email, code: sent.append(email) or True))
    body = make_auth_client(db).post("/api/forgot-password",
                                     json={"email": SHARED_EMAIL,
                                           "tenant_slug": "tenant-a"}).get_json()
    assert body["success"] is True and "tenant_required" not in body
    assert sent == [SHARED_EMAIL]
    # The challenge binds to tenant A's user id only.
    assert [record["user_id"] for record in db.reset_rows] == [1]


def test_forgot_password_still_responds_generically_for_unknown_email(monkeypatch):
    db = wire(monkeypatch, two_tenant_db())
    sent = []
    monkeypatch.setattr(MailService, "send_otp_email",
                        staticmethod(lambda email, code: sent.append(email) or True))
    body = make_auth_client(db).post("/api/forgot-password",
                                     json={"email": "nobody@company.com"}).get_json()
    assert body["success"] is True
    assert "tenant_required" not in body
    assert sent == [] and db.reset_rows == []


def seeded_reset(user_id=1, challenge_id=CHALLENGE):
    return {"id": 501, "user_id": user_id, "challenge_id": challenge_id,
            "token": code_digest(user_id, challenge_id, RESET_CODE),
            "attempts": 0, "used": False, "unexpired": 1}


def reset_db(monkeypatch, user_id=1, attempts=0):
    db = two_tenant_db()
    db.reset_rows.append(dict(seeded_reset(user_id), attempts=attempts))
    return wire(monkeypatch, db)


# ── Verify and consume: the challenge only works in its own workspace ───────
def test_verify_reset_token_asks_for_workspace_when_email_is_shared(monkeypatch):
    db = reset_db(monkeypatch)
    body = make_auth_client(db).post("/api/verify-reset-token", json={
        "email": SHARED_EMAIL, "challenge_id": CHALLENGE, "token": RESET_CODE}).get_json()
    assert body["code"] == "TENANT_REQUIRED"
    assert body["workspaces"][0]["slug"] == "tenant-a"


def test_verify_reset_token_succeeds_only_in_the_owning_workspace(monkeypatch):
    db = reset_db(monkeypatch, user_id=1)
    body = make_auth_client(db).post("/api/verify-reset-token", json={
        "email": SHARED_EMAIL, "challenge_id": CHALLENGE, "token": RESET_CODE,
        "tenant_slug": "tenant-a"}).get_json()
    assert body == {"success": True, "message": "Code verified."}
    # The wrong workspace owns no such challenge and must not consume it.
    other = make_auth_client(db).post("/api/verify-reset-token", json={
        "email": SHARED_EMAIL, "challenge_id": CHALLENGE, "token": RESET_CODE,
        "tenant_slug": "tenant-b"})
    assert other.status_code == 400
    assert db.reset_rows[0]["used"] is False


def test_reset_password_now_updates_only_the_owning_tenants_identity(monkeypatch):
    db = reset_db(monkeypatch, user_id=1)
    response = make_auth_client(db).post("/api/reset-password-now", json={
        "email": SHARED_EMAIL, "challenge_id": CHALLENGE, "token": RESET_CODE,
        "password": "New-Secret-99!", "tenant_slug": "tenant-a"})
    assert response.status_code == 200
    assert response.get_json()["message"] == "Password updated. Sign in again."
    # Only tenant A's identity row is mutated.
    assert [change[1] for change in db.password_changes] == [1]
    assert db.reset_rows[0]["used"] is True


def test_reset_password_now_increments_attempts_on_wrong_code(monkeypatch):
    db = reset_db(monkeypatch, user_id=1)
    response = make_auth_client(db).post("/api/reset-password-now", json={
        "email": SHARED_EMAIL, "challenge_id": CHALLENGE, "token": "000000",
        "password": "New-Secret-99!", "tenant_slug": "tenant-a"})
    assert response.status_code == 400
    assert db.reset_rows[0]["attempts"] == 1
    assert db.password_changes == []








