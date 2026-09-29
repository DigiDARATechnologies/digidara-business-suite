"""Shared validation for workforce records accepted by public API routes."""
from decimal import Decimal, InvalidOperation
from datetime import datetime, date
import re


EMAIL_RE = re.compile(r"^[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+$")
USERNAME_RE = re.compile(r"^[a-z0-9._-]+$")
MARKUP_RE = re.compile(r"[<>]")
MAX_MONEY = Decimal("99999999.99")

TEXT_FIELDS = {
    "first_name": ("First name", 100),
    "last_name": ("Last name", 100),
    "department": ("Department", 100),
    "designation": ("Designation", 100),
    "phone": ("Phone", 20),
    "employment_type": ("Employment type", 50),
}
MONEY_FIELDS = ("basic_salary", "hra", "allowances", "deductions", "pf_deduction", "tds")
ALIASES = {
    "first_name": ("first_name", "firstName"),
    "last_name": ("last_name", "lastName"),
    "email": ("email",),
    "personal_email": ("personal_email", "personalEmail"),
    "username": ("username",),
    "department": ("department",),
    "designation": ("designation", "role"),
    "phone": ("phone",),
    "dob": ("dob", "dateOfBirth", "date_of_birth"),
    "employment_type": ("employment_type", "employmentType"),
    "basic_salary": ("basic_salary", "basicSalary", "salary"),
    "hra": ("hra",),
    "allowances": ("allowances",),
    "deductions": ("deductions",),
    "pf_deduction": ("pf_deduction", "pfDeduction"),
    "tds": ("tds",),
}


class ValidationError(ValueError):
    pass


def _provided(data, field):
    for key in ALIASES[field]:
        if key in data:
            return True, data[key]
    return False, None


def validate_employee_payload(data, require_identity=False):
    if not isinstance(data, dict):
        raise ValidationError("Expected an object.")

    normalized = {}
    required = ("first_name", "last_name", "email") if require_identity else ()
    for field in required:
        present, value = _provided(data, field)
        if not present or value is None or not str(value).strip():
            raise ValidationError("First name, last name, and email are required.")

    for field, (label, limit) in TEXT_FIELDS.items():
        present, value = _provided(data, field)
        if not present:
            continue
        value = "" if value is None else str(value).strip()
        if len(value) > limit:
            raise ValidationError(f"{label} must not exceed {limit} characters.")
        if MARKUP_RE.search(value):
            raise ValidationError(f"{label} must not contain '<' or '>'.")
        # Phone validation: must be exactly 10 digits if provided
        if field == "phone" and value:
            if not value.isdigit() or len(value) != 10:
                raise ValidationError("Phone must be a 10-digit number.")
        normalized[field] = value

    for field, label in (("email", "Email"), ("personal_email", "Personal email")):
        present, value = _provided(data, field)
        if not present:
            continue
        value = "" if value is None else str(value).strip().lower()
        if value and (len(value) > 255 or not EMAIL_RE.fullmatch(value)):
            raise ValidationError(f"{label} must be a valid email address.")
        normalized[field] = value

    # DOB validation: must be a valid date in the past with reasonable age
    present, dob_value = _provided(data, "dob")
    if present and dob_value:
        try:
            from dateutil import parser
            dob = parser.parse(str(dob_value))
            if dob.date() > date.today():
                raise ValidationError("Date of birth must be in the past.")
            # Calculate age and ensure it's reasonable (between 0 and 120 years)
            age = (date.today() - dob.date()).days // 365
            if age < 0 or age > 120:
                raise ValidationError("Date of birth must represent a reasonable age (0-120 years).")
            normalized["dob"] = dob.strftime('%Y-%m-%d')
        except (ValueError, AttributeError) as e:
            if isinstance(e, ValidationError):
                raise
            raise ValidationError("Date of birth must be a valid date.")

    present, username = _provided(data, "username")
    if present:
        username = "" if username is None else str(username).strip().lower()
        if not username or len(username) > 50 or not USERNAME_RE.fullmatch(username):
            raise ValidationError("Username may contain only lowercase letters, numbers, '.', '_' and '-'.")
        normalized["username"] = username

    for field in MONEY_FIELDS:
        present, value = _provided(data, field)
        if not present:
            continue
        if value in (None, ""):
            amount = Decimal("0")
        else:
            try:
                amount = Decimal(str(value))
            except (InvalidOperation, ValueError):
                raise ValidationError(f"{field.replace('_', ' ').title()} must be a valid amount.")
        if not amount.is_finite() or amount < 0 or amount > MAX_MONEY:
            raise ValidationError(f"{field.replace('_', ' ').title()} must be between 0 and {MAX_MONEY}.")
        normalized[field] = float(amount)

    return normalized


def validate_department_name(value):
    name = "" if value is None else str(value).strip()
    if not name or len(name) > 100:
        raise ValidationError("Department name must contain 1 to 100 characters.")
    if MARKUP_RE.search(name):
        raise ValidationError("Department name must not contain '<' or '>'.")
    return name


def generated_username(first_name, employee_id):
    stem = re.sub(r"[^a-z0-9._-]", "", str(first_name or "").strip().lower()) or "employee"
    suffix = str(employee_id)
    return f"{stem[:50 - len(suffix)]}{suffix}"
