"""Phase 1 P1 employee server-side search/filter tests on disposable MySQL.

Hooks into the shared `state` fixture from test_phase_a (real Flask app +
disposable MySQL + JWT sessions). Every test seeds only what it needs; the
fixture truncates the schema between tests, so no permanent data is created.
"""

import pytest

from test_phase_a import state


def _seed_employee(state, employee_id, name, email, designation, department_id=None, status='Active', tenant_id=1):
    first, last = name.split(' ', 1)
    state['sql'](
        "INSERT INTO employees (id, tenant_id, employee_number, first_name, last_name, email, designation, department, department_id, status) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (employee_id, tenant_id, employee_id, first, last, email, designation, designation or None, department_id, status),
    )


def _names(response):
    return sorted(row['name'] for row in response.json['data'])


DEFAULT_EMPLOYEES = 3  # 101, 102, 103 seeded by the state fixture for tenant 1


# ── Search ──────────────────────────────────────────────────────────────────

def test_no_params_preserves_existing_behavior(state):
    response = state['call']('GET', '/api/employees', 3)
    assert response.status_code == 200
    body = response.json
    assert body['success'] is True
    assert len(body['data']) == DEFAULT_EMPLOYEES
    assert body['pagination']['page'] == 1
    assert body['pagination']['page_size'] == 100
    assert body['pagination']['total'] == DEFAULT_EMPLOYEES
    assert body['pagination']['total_pages'] == 1
    # Existing field names are preserved
    assert body['data'][0]['employeeId'] == '101'
    assert body['data'][0]['name'] is not None


def test_search_name_partial(state):
    _seed_employee(state, 301, 'Vishwanath Rajendran', 'vish@example.invalid', 'AI Engineer', 1)
    _seed_employee(state, 302, 'Arun Kumar', 'arun@gmail.com', 'Software Engineer', 1)
    response = state['call']('GET', '/api/employees?search=vis', 3)
    assert response.status_code == 200
    assert _names(response) == ['Vishwanath Rajendran']
    assert response.json['pagination']['total'] == 1


def test_search_email_partial(state):
    _seed_employee(state, 301, 'Vishwanath Rajendran', 'vish@gmail.com', 'AI Engineer', 1)
    _seed_employee(state, 302, 'Arun Kumar', 'arun@example.invalid', 'Software Engineer', 1)
    response = state['call']('GET', '/api/employees?search=gmail', 3)
    assert response.status_code == 200
    assert _names(response) == ['Vishwanath Rajendran']


def test_search_designation_partial(state):
    _seed_employee(state, 301, 'Vishwanath Rajendran', 'vish@example.invalid', 'Senior AI Engineer', 1)
    _seed_employee(state, 302, 'Arun Kumar', 'arun@example.invalid', 'Software Engineer', 1)
    _seed_employee(state, 303, 'Priya Menon', 'priya@example.invalid', 'Designer', 1)
    response = state['call']('GET', '/api/employees?search=engineer', 3)
    assert response.status_code == 200
    assert _names(response) == ['Arun Kumar', 'Vishwanath Rajendran']


def test_search_numeric_employee_id_exact(state):
    # IDs containing digits appear nowhere else in name/email/designation so the
    # match can only come from the exact tenant-local employee number.
    _seed_employee(state, 1001, 'Alpha Gamma', 'alpha@example.invalid', 'Lead', 1)
    _seed_employee(state, 1002, 'Beta Delta', 'beta@example.invalid', 'Engineer', 1)
    response = state['call']('GET', '/api/employees?search=1001', 3)
    assert response.status_code == 200
    assert [row['employeeId'] for row in response.json['data']] == ['1001']
    # Arbitrary text is never interpreted as an ID
    response = state['call']('GET', '/api/employees?search=epsilon', 3)
    assert response.status_code == 200
    assert response.json['data'] == []


def test_search_no_match(state):
    _seed_employee(state, 301, 'Vishwanath Rajendran', 'vish@example.invalid', 'AI Engineer', 1)
    response = state['call']('GET', '/api/employees?search=zzznotfound', 3)
    assert response.status_code == 200
    assert response.json['data'] == []
    assert response.json['pagination']['total'] == 0


def test_search_whitespace_only_is_no_search(state):
    _seed_employee(state, 301, 'Vishwanath Rajendran', 'vish@example.invalid', 'AI Engineer', 1)
    response = state['call']('GET', '/api/employees?search=%20%20%20', 3)
    assert response.status_code == 200
    assert response.json['pagination']['total'] == DEFAULT_EMPLOYEES + 1


# ── Department filter ───────────────────────────────────────────────────────

def test_department_filter(state):
    _seed_employee(state, 301, 'Vishwanath Rajendran', 'vish@example.invalid', 'AI Engineer', 1)
    # Priya has no department assignment, so the department_id=1 filter must exclude her.
    _seed_employee(state, 302, 'Priya Menon', 'priya@example.invalid', 'Designer')
    response = state['call']('GET', '/api/employees?department_id=1', 3)
    assert response.status_code == 200
    assert _names(response) == ['Vishwanath Rajendran']


def test_department_filter_other_tenant_does_not_leak(state):
    # Department 2 belongs to tenant 2; a tenant 1 admin must see an empty
    # result, not a 200 with tenant 2 data and not a cross-tenant existence leak.
    _seed_employee(state, 999, 'Vis TenantB', 'visb@example.invalid', 'AI Engineer', 2, tenant_id=2)
    response = state['call']('GET', '/api/employees?department_id=2', 3)
    assert response.status_code == 200
    assert response.json['data'] == []
    assert response.json['pagination']['total'] == 0


@pytest.mark.parametrize('value', ['abc', '-1', '1.5', '0'])
def test_department_invalid_values_rejected(state, value):
    response = state['call']('GET', f'/api/employees?department_id={value}', 3)
    assert response.status_code == 400


# ── Role / designation filter ───────────────────────────────────────────────

def test_role_exact_designation(state):
    _seed_employee(state, 301, 'Vishwanath Rajendran', 'vish@example.invalid', 'AI Engineer', 1)
    _seed_employee(state, 302, 'Arun Kumar', 'arun@example.invalid', 'Software Engineer', 1)
    response = state['call']('GET', '/api/employees?role=AI Engineer', 3)
    assert response.status_code == 200
    assert _names(response) == ['Vishwanath Rajendran']
    # LOWER() comparison follows the existing project convention
    assert _names(state['call']('GET', '/api/employees?role=ai engineer', 3)) == ['Vishwanath Rajendran']


def test_role_too_long_rejected(state):
    response = state['call']('GET', '/api/employees?role=' + ('r' * 101), 3)
    assert response.status_code == 400


# ── Status filter ───────────────────────────────────────────────────────────

def test_status_defaults_to_active(state):
    _seed_employee(state, 301, 'Vishwanath Rajendran', 'vish@example.invalid', 'AI Engineer', 1, status='Active')
    _seed_employee(state, 302, 'Priya Menon', 'priya@example.invalid', 'Designer', 1, status='Inactive')
    response = state['call']('GET', '/api/employees', 3)
    # The state fixture pre-seeds three Active 'Test Worker' employees for
    # tenant 1; they remain visible while the Inactive seed is excluded.
    assert _names(response) == ['Test Worker', 'Test Worker', 'Test Worker', 'Vishwanath Rajendran']


def test_status_inactive_filter(state):
    _seed_employee(state, 301, 'Vishwanath Rajendran', 'vish@example.invalid', 'AI Engineer', 1, status='Active')
    _seed_employee(state, 302, 'Priya Menon', 'priya@example.invalid', 'Designer', 1, status='Inactive')
    response = state['call']('GET', '/api/employees?status=Inactive', 3)
    assert response.status_code == 200
    assert _names(response) == ['Priya Menon']


@pytest.mark.parametrize('value', ['Pending', 'Deleted', 'active', 'Active '])
def test_status_invalid_values_rejected(state, value):
    response = state['call']('GET', f'/api/employees?status={value}', 3)
    assert response.status_code == 400


# ── Combined filters ────────────────────────────────────────────────────────

def test_search_plus_department(state):
    _seed_employee(state, 301, 'Vishwanath Rajendran', 'vish@example.invalid', 'AI Engineer', 1)
    # Arun's name matches the search term but he has no department assignment,
    # so the department_id=1 filter must exclude him.
    _seed_employee(state, 302, 'Arun Engineer', 'arun@example.invalid', 'Designer')
    response = state['call']('GET', '/api/employees?search=engineer&department_id=1', 3)
    assert _names(response) == ['Vishwanath Rajendran']


def test_search_plus_role(state):
    _seed_employee(state, 301, 'Vishwanath Rajendran', 'vish@example.invalid', 'AI Engineer', 1)
    _seed_employee(state, 302, 'Arun Kumar', 'arun@example.invalid', 'Software Engineer', 1)
    response = state['call']('GET', '/api/employees?search=vish&role=Software Engineer', 3)
    assert response.json['data'] == []
    response = state['call']('GET', '/api/employees?search=vish&role=AI Engineer', 3)
    assert _names(response) == ['Vishwanath Rajendran']
def test_search_too_long_rejected(state):
    response = state['call']('GET', '/api/employees?search=' + ('a' * 101), 3)
    assert response.status_code == 400


# ── Pagination ──────────────────────────────────────────────────────────────

def _seed_bulk(state, count, start_id=1001):
    for i in range(count):
        employee_id = start_id + i
        state['sql'](
            "INSERT INTO employees (id, tenant_id, employee_number, first_name, last_name, email, designation, department, department_id, status) "
            "VALUES (%s, 1, %s, %s, 'User', %s, %s, NULL, %s, 'Active')",
            (employee_id, employee_id, f'Bulk{i}', f'bulk{employee_id}@example.invalid', 'Engineer', 1),
        )


def test_pagination_filtered_before_paginate(state):
    _seed_bulk(state, 150)
    # 150 matching employees exceed the old 100-row client-filter ceiling
    page1 = state['call']('GET', '/api/employees?search=Bulk&page=1&page_size=20', 3)
    assert page1.status_code == 200
    body1 = page1.json
    assert len(body1['data']) == 20
    assert body1['pagination']['total'] == 150
    assert body1['pagination']['total_pages'] == 8
    page2 = state['call']('GET', '/api/employees?search=Bulk&page=2&page_size=20', 3)
    ids1 = [row['id'] for row in body1['data']]
    ids2 = [row['id'] for row in page2.json['data']]
    assert ids1 != ids2
    assert all(a < b for a in ids1 for b in ids2)  # ORDER BY e.id ASC
    last = state['call']('GET', '/api/employees?search=Bulk&page=8&page_size=20', 3)
    assert len(last.json['data']) == 10


def test_pagination_beyond_first_hundred_without_search(state):
    _seed_bulk(state, 150)
    response = state['call']('GET', '/api/employees?page=2&page_size=100', 3)
    assert response.status_code == 200
    body = response.json
    assert body['pagination']['total'] == DEFAULT_EMPLOYEES + 150
    assert len(body['data']) == 53
    assert body['pagination']['total_pages'] == 2


# ── LIKE escaping ───────────────────────────────────────────────────────────

def test_like_escaping_percent(state):
    _seed_employee(state, 301, 'Percent Host', 'percent@example.invalid', 'Ops', 1)
    response = state['call']('GET', '/api/employees?search=%25', 3)  # search=%
    assert response.status_code == 200
    assert response.json['data'] == []
    response = state['call']('GET', '/api/employees?search=Percent', 3)
    assert _names(response) == ['Percent Host']


def test_like_escaping_underscore(state):
    _seed_employee(state, 301, 'A_B Literal', 'literal@example.invalid', 'Ops', 1)
    # _ must match the literal character, not any character
    response = state['call']('GET', '/api/employees?search=A_B', 3)
    assert _names(response) == ['A_B Literal']
    response = state['call']('GET', '/api/employees?search=AB', 3)
    assert response.json['data'] == []


def test_like_escaping_backslash(state):
    _seed_employee(state, 301, 'Back Slash', 'back@example.invalid', 'Ops', 1)
    response = state['call']('GET', '/api/employees?search=%5C', 3)  # search=\
    assert response.status_code == 200
    assert response.json['data'] == []


# ── Tenant isolation ────────────────────────────────────────────────────────

def test_employee_id_search_is_tenant_scoped(state):
    # Employee 999 exists in tenant 2 only; tenant 1 must not see it via the
    # numeric ID exact-match path.
    _seed_employee(state, 999, 'Vis TenantB', 'visb@example.invalid', 'AI Engineer', 2, tenant_id=2)
    _seed_employee(state, 301, 'Vishwanath Rajendran', 'vish@example.invalid', 'AI Engineer', 1)
    response = state['call']('GET', '/api/employees?search=999', 3)
    assert response.status_code == 200
    assert response.json['data'] == []
    # Name search also stays inside the tenant
    response = state['call']('GET', '/api/employees?search=vis', 3)
    assert _names(response) == ['Vishwanath Rajendran']


def test_combined_filters_are_tenant_scoped(state):
    _seed_employee(state, 999, 'Vis TenantB', 'visb@example.invalid', 'AI Engineer', 2, tenant_id=2)
    response = state['call']('GET', '/api/employees?search=vis&role=AI Engineer&department_id=2', 3)
    assert response.status_code == 200
    assert response.json['data'] == []


def test_regular_listing_is_tenant_scoped(state):
    _seed_employee(state, 999, 'Vis TenantB', 'visb@example.invalid', 'AI Engineer', 2, tenant_id=2)
    response = state['call']('GET', '/api/employees?page_size=200', 3)
    assert all(row['id'] != 999 for row in response.json['data'])


# ── Permission ──────────────────────────────────────────────────────────────

def test_employee_role_has_no_directory_access(state):
    # uid 1 is an EMPLOYEE membership without employee.read
    response = state['call']('GET', '/api/employees', 1)
    assert response.status_code == 403
