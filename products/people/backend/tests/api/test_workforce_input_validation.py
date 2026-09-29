import pytest
from flask import Flask, g
from unittest.mock import patch

from routes.departments import departments_bp
from routes.employees import employees_bp
from services.workforce_validation import (
    ValidationError,
    generated_username,
    validate_department_name,
    validate_employee_payload,
)


def _client():
    app = Flask(__name__)

    @app.before_request
    def context():
        g.tenant_id = 41
        g.user_id = 7
        g.user_role = "COMPANY_ADMIN"
        g.permissions = frozenset({"*"})

    app.register_blueprint(employees_bp, url_prefix="/api/employees")
    app.register_blueprint(departments_bp, url_prefix="/api/departments")
    return app.test_client()


@pytest.mark.parametrize("payload", [
    {"first_name": "Valid", "last_name": "Person", "email": "not-an-email"},
    {"first_name": "<img src=x>", "last_name": "Person", "email": "valid@example.com"},
    {"first_name": "A" * 5000, "last_name": "Person", "email": "valid@example.com"},
    {"first_name": "Valid", "last_name": "Person", "email": "valid@example.com", "salary": -50000},
])
def test_invalid_employee_create_values_are_rejected(payload):
    with pytest.raises(ValidationError):
        validate_employee_payload(payload, require_identity=True)


@pytest.mark.parametrize("field", ["basic_salary", "hra", "allowances", "deductions", "pf_deduction", "tds"])
def test_all_negative_salary_components_are_rejected_on_update(field):
    with pytest.raises(ValidationError):
        validate_employee_payload({field: -1})


def test_valid_employee_values_are_normalized():
    result = validate_employee_payload({
        "firstName": "  Jane ", "lastName": " Doe ", "email": " JANE@EXAMPLE.COM ",
        "basicSalary": "50000.25", "username": "jane.doe",
    }, require_identity=True)

    assert result == {
        "first_name": "Jane", "last_name": "Doe", "email": "jane@example.com",
        "username": "jane.doe", "basic_salary": 50000.25,
    }


@pytest.mark.parametrize("name", ["<img src=x onerror=alert(1)>", "A" * 101, "   "])
def test_invalid_department_names_are_rejected(name):
    with pytest.raises(ValidationError):
        validate_department_name(name)


def test_generated_username_contains_only_supported_characters_and_fits_column():
    username = generated_username("<img src=x onerror=alert(1)> Jane O'Neil", 25)

    assert username == "imgsrcxonerroralert1janeoneil25"
    assert len(username) <= 50
    assert all(character.islower() or character.isdigit() or character in "._-" for character in username)


@pytest.mark.parametrize("payload", [
    {"first_name": "Valid", "last_name": "Person", "email": "not-an-email"},
    {"first_name": "<img src=x onerror=alert(1)>", "last_name": "Person", "email": "valid@example.com"},
    {"first_name": "Valid", "last_name": "Person", "email": "valid@example.com", "salary": -50000},
    {"first_name": "A" * 5000, "last_name": "Person", "email": "valid@example.com"},
])
def test_employee_api_rejects_invalid_payload_before_database_write(payload):
    with patch("routes.employees.get_db_connection") as database:
        response = _client().post("/api/employees", json=payload)

    assert response.status_code == 400
    assert response.json["success"] is False
    database.assert_not_called()


def test_department_api_rejects_markup_before_database_write():
    with patch("routes.departments.get_db_connection") as database:
        response = _client().post("/api/departments", json={"name": "<img src=x onerror=alert(1)>"})

    assert response.status_code == 400
    assert response.json["success"] is False
    database.assert_not_called()


@pytest.mark.parametrize("phone", ["abc123", "123456789", "12345678901", "12-34-56", "+91-9876543210"])
def test_invalid_phone_numbers_are_rejected(phone):
    with pytest.raises(ValidationError):
        validate_employee_payload({
            "first_name": "Valid", "last_name": "Person", "email": "valid@example.com", "phone": phone
        }, require_identity=True)


def test_valid_phone_number_is_accepted():
    result = validate_employee_payload({
        "first_name": "Valid", "last_name": "Person", "email": "valid@example.com", "phone": "9876543210"
    }, require_identity=True)
    assert result["phone"] == "9876543210"


@pytest.mark.parametrize("dob", ["2090-01-01", "2100-12-31", "2027-01-01"])
def test_future_dob_is_rejected(dob):
    with pytest.raises(ValidationError):
        validate_employee_payload({
            "first_name": "Valid", "last_name": "Person", "email": "valid@example.com", "dob": dob
        }, require_identity=True)


@pytest.mark.parametrize("dob", ["1900-01-01", "1899-12-31"])
def test_unreasonably_old_dob_is_rejected(dob):
    with pytest.raises(ValidationError):
        validate_employee_payload({
            "first_name": "Valid", "last_name": "Person", "email": "valid@example.com", "dob": dob
        }, require_identity=True)


def test_valid_dob_is_accepted():
    result = validate_employee_payload({
        "first_name": "Valid", "last_name": "Person", "email": "valid@example.com", "dob": "1990-01-01"
    }, require_identity=True)
    assert result["dob"] == "1990-01-01"


def test_dob_accepts_date_of_birth_alias():
    result = validate_employee_payload({
        "first_name": "Valid", "last_name": "Person", "email": "valid@example.com", "dateOfBirth": "1990-01-01"
    }, require_identity=True)
    assert result["dob"] == "1990-01-01"
