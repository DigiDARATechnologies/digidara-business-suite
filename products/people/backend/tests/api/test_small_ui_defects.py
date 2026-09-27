from pathlib import Path


PRODUCT = Path(__file__).resolve().parents[3]


def source(relative_path):
    return (PRODUCT / relative_path).read_text(encoding="utf-8")


def test_joining_date_sort_keeps_unknown_dates_last():
    employees = source("backend/routes/employees.py")
    assert "ORDER BY (e.joining_date IS NULL) ASC, e.joining_date {order_key.upper()}, e.id ASC" in employees


def test_profile_employee_status_uses_approved_leave_today():
    employees = source("backend/routes/employees.py")
    profile_route = employees[employees.index("def get_employee(id):"):employees.index("@employees_bp.route('/email/")]
    assert "APPROVED_LEAVE_TODAY_SQL" in profile_route
    assert "transformed_emp['status'] = emp.get('effective_status')" in profile_route


def test_payroll_generation_skips_employees_without_salary_structure():
    payroll = source("backend/services/payroll_integrity.py")
    route = source("backend/routes/admin_payroll.py")
    payments = source("client/src/pages/employees/payments.tsx")
    assert "(COALESCE(e.basic_salary,0) + COALESCE(e.hra,0) + COALESCE(e.allowances,0)) > 0" in payroll
    assert '"salary_missing_count": salary_missing_count' in route
    assert "Set salary details for eligible employees first" in route
    assert "toast.warning(message)" in payments
    assert "generationNotice" in payments


def test_profile_experience_and_department_validation_are_explicit():
    profile = source("client/src/pages/employee/profile.tsx")
    directory = source("client/src/pages/employees/profiles.tsx")
    experience_card = profile[profile.index(">Experience<"):profile.index(">Experience<") + 700]

    assert "formatExperience(profileData.joining_date)" in experience_card
    assert "profileData.department" not in experience_card
    assert '"Please select a department"' in directory
