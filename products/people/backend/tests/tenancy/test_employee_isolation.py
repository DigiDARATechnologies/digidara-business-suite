from flask import Flask, g

from authorization import ROLE_PERMISSIONS
from routes import employees as employee_routes

EMPLOYEES = {
    101: {"id": 101, "tenant_id": 1, "first_name": "Alice", "last_name": "A", "email": "alice@a.test", "phone": None, "department": "HR", "designation": "HR", "basic_salary": 1, "status": "Active", "joining_date": None, "hra": 0, "allowances": 0, "deductions": 0, "employment_type": "Full-time", "profile_picture": None, "role": "Employee"},
    102: {"id": 102, "tenant_id": 2, "first_name": "Bob", "last_name": "B", "email": "bob@b.test", "phone": None, "department": "HR", "designation": "HR", "basic_salary": 1, "status": "Active", "joining_date": None, "hra": 0, "allowances": 0, "deductions": 0, "employment_type": "Full-time", "profile_picture": None, "role": "Employee"},
}


class Cursor:
    def __init__(self): self._one = None; self._all = []; self.lastrowid = 0; self.rowcount = 0
    def execute(self, sql, params=()):
        normalized = " ".join(sql.split()).lower(); self._one, self._all, self.rowcount = None, [], 0
        if "count(*) as total" in normalized:
            self._one = {"total": sum(e["tenant_id"] == params[0] for e in EMPLOYEES.values())}
        elif "from employees e" in normalized and "where e.tenant_id" in normalized:
            # The list projection binds today's date for effective leave status
            # before the tenant-scoped WHERE parameters.
            tenant_id = params[1] if "as effective_status" in normalized else params[0]
            self._all = [e.copy() for e in EMPLOYEES.values() if e["tenant_id"] == tenant_id]
        elif "where e.id = %s and e.tenant_id = %s" in normalized:
            employee = EMPLOYEES.get(params[0]); self._one = employee.copy() if employee and employee["tenant_id"] == params[1] else None
        elif "where e.email = %s and e.tenant_id = %s" in normalized:
            self._one = next((e.copy() for e in EMPLOYEES.values() if e["email"] == params[0] and e["tenant_id"] == params[1]), None)
        elif "select id from employees where id=%s and tenant_id=%s" in normalized or "select id from employees where id = %s and tenant_id=%s" in normalized:
            employee = EMPLOYEES.get(params[0]); self._one = {"id": employee["id"]} if employee and employee["tenant_id"] == params[1] else None
    def fetchone(self): return self._one
    def fetchall(self): return self._all
    def close(self): pass


class Connection:
    def cursor(self, dictionary=False): return Cursor()
    def close(self): pass
    def commit(self): pass
    def rollback(self): pass


def make_app(monkeypatch):
    monkeypatch.setattr(employee_routes, "get_db_connection", lambda: Connection())
    test_app = Flask(__name__); test_app.config["TESTING"] = True
    @test_app.before_request
    def tenant_a_admin():
        g.tenant_id = 1; g.user_id = 1; g.employee_id = 101; g.user_role = "COMPANY_ADMIN"
        g.permissions = frozenset(ROLE_PERMISSIONS["COMPANY_ADMIN"])
    test_app.register_blueprint(employee_routes.employees_bp, url_prefix="/api/employees")
    return test_app


def test_tenant_a_admin_cannot_get_guessed_tenant_b_employee(monkeypatch):
    assert make_app(monkeypatch).test_client().get("/api/employees/102").status_code == 404


def test_tenant_a_admin_cannot_update_tenant_b_employee(monkeypatch):
    assert make_app(monkeypatch).test_client().put("/api/employees/102", json={"first_name": "stolen"}).status_code == 404


def test_tenant_a_admin_cannot_delete_tenant_b_employee(monkeypatch):
    assert make_app(monkeypatch).test_client().delete("/api/employees/102").status_code == 404


def test_tenant_a_search_cannot_find_tenant_b_employee(monkeypatch):
    assert make_app(monkeypatch).test_client().get("/api/employees/email/bob@b.test").status_code == 404


def test_tenant_a_list_export_source_excludes_tenant_b(monkeypatch):
    response = make_app(monkeypatch).test_client().get("/api/employees/")
    assert response.status_code == 200
    assert [row["id"] for row in response.get_json()["data"]] == [101]


def test_tenant_a_employee_cannot_access_tenant_b_self_service(context_app):
    with context_app.test_request_context():
        g.permissions = frozenset(ROLE_PERMISSIONS["EMPLOYEE"]); g.employee_id = 101
        from authorization import can_access_employee
        assert not can_access_employee(102)
