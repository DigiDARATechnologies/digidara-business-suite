"""Field-level response serializers with explicit allowlists (F-01, F-02)."""
from decimal import Decimal
from flask import g
from authorization import has_permission


def can_view_financials(target_employee_id=None) -> bool:
    user_role = getattr(g, "user_role", "")
    if user_role in ("PLATFORM_SUPER_ADMIN", "COMPANY_ADMIN", "PAYROLL_MANAGER"):
        return True
    if has_permission("payroll.manage"):
        return True
    if target_employee_id is not None and str(getattr(g, "employee_id", "")) == str(target_employee_id):
        return True
    return False


def _safe_float(value, default=0.0):
    if value is None:
        return default
    return float(value) if isinstance(value, Decimal) else value


_ME_PROFILE_ALLOWLIST = (
    "id", "tenant_id", "employee_number", "first_name", "last_name", "email", "phone",
    "personal_email", "alt_phone", "emergency_contact", "dob", "gender", "blood_group",
    "marital_status", "nationality", "address_line1", "address_line2", "city", "state",
    "pincode", "country", "department", "department_id", "designation", "employment_type",
    "joining_date", "status", "work_location", "shift", "work_days", "weekly_off",
    "profile_picture", "bank_holder", "bank_name", "bank_account", "bank_ifsc",
    "bank_branch", "account_type", "basic_salary", "hra", "allowances", "deductions",
    "pf_deduction", "tds",
)


def serialize_me_profile(row: dict) -> dict:
    """Return only allowlisted profile fields, stripping *_encrypted and internal columns."""
    if not isinstance(row, dict):
        return {}
    out = {}
    for key in _ME_PROFILE_ALLOWLIST:
        if key in row:
            val = row[key]
            out[key] = float(val) if isinstance(val, Decimal) else val
    return out
