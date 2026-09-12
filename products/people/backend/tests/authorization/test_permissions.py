from flask import g

from authorization import ROLE_PERMISSIONS, can_access_employee


def test_employee_can_only_access_self(context_app):
    with context_app.test_request_context():
        g.permissions = frozenset(ROLE_PERMISSIONS["EMPLOYEE"])
        g.employee_id = 101
        assert can_access_employee(101)
        assert not can_access_employee(102)


def test_company_admin_has_employee_permissions():
    permissions = ROLE_PERMISSIONS["COMPANY_ADMIN"]
    assert {"employee.read", "employee.create", "employee.update", "employee.delete"} <= permissions
