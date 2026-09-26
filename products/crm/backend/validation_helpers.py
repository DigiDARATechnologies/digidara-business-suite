"""
Shared validation helpers for CRM backend
Provides common validation functions used across different routes
"""

import re
from flask import jsonify


def validate_email(email: str):
    """
    Validate email format
    Returns (is_valid, error_message)
    """
    if not email or not isinstance(email, str):
        return False, "Email is required"
    
    email = email.strip().lower()
    
    # Basic email validation regex
    email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    if not re.match(email_pattern, email):
        return False, "Invalid email format"
    
    # Check for obviously invalid emails
    if '@' not in email or '.' not in email.split('@')[-1]:
        return False, "Invalid email format"
    
    # Check length
    if len(email) > 255:
        return False, "Email is too long"
    
    # Check for invalid patterns
    if email.startswith('.') or email.endswith('.'):
        return False, "Invalid email format"
    
    if '..' in email:
        return False, "Invalid email format"
    
    return True, ""


def validate_required_string(value: str, field_name: str, min_length: int = 1, max_length: int = 255):
    """
    Validate a required string field
    Returns (is_valid, error_message)
    """
    if not value or not isinstance(value, str):
        return False, f"{field_name} is required"
    
    value = value.strip()
    
    if len(value) < min_length:
        return False, f"{field_name} must be at least {min_length} character(s)"
    
    if len(value) > max_length:
        return False, f"{field_name} is too long"
    
    return True, ""


def validate_phone(phone: str):
    """
    Validate phone number format
    Returns (is_valid, error_message)
    """
    if not phone or not isinstance(phone, str):
        return False, "Phone number is required"
    
    phone = phone.strip()
    
    # Remove common formatting characters
    phone = re.sub(r'[\s\-\(\)\+]', '', phone)
    
    # Check if it's mostly digits
    if not re.match(r'^[0-9]{10,15}$', phone):
        return False, "Invalid phone number format"
    
    return True, ""


def validate_password(password: str, confirm_password: str = None):
    """
    Validate password strength
    Returns (is_valid, error_message)
    """
    if not password or not isinstance(password, str):
        return False, "Password is required"
    
    if len(password) < 8:
        return False, "Password must contain at least 8 characters"
    
    if len(password) > 128:
        return False, "Password is too long"
    
    if confirm_password is not None and password != confirm_password:
        return False, "Passwords do not match"
    
    return True, ""


def validate_title(title: str, field_name: str = "Title"):
    """
    Validate title field (e.g., task title, lead title)
    Returns (is_valid, error_message)
    """
    if not title or not isinstance(title, str):
        return False, f"{field_name} is required"
    
    title = title.strip()
    
    if not title:
        return False, f"{field_name} cannot be empty"
    
    if len(title) < 2:
        return False, f"{field_name} must be at least 2 characters"
    
    if len(title) > 255:
        return False, f"{field_name} is too long"
    
    return True, ""


def validate_required_fields(data: dict, required_fields: list):
    """
    Validate that all required fields are present and non-empty
    Returns (is_valid, error_message)
    """
    for field in required_fields:
        value = data.get(field)
        if not value or (isinstance(value, str) and not value.strip()):
            return False, f"{field.replace('_', ' ').title()} is required"
    
    return True, ""


def validate_field_length(value: str, field_name: str, min_length: int = 0, max_length: int = 255):
    """
    Validate field length
    Returns (is_valid, error_message)
    """
    if not value:
        return True, ""  # Empty values are handled by required field validation
    
    value = str(value).strip()
    
    if len(value) < min_length:
        return False, f"{field_name} must be at least {min_length} character(s)"
    
    if len(value) > max_length:
        return False, f"{field_name} is too long (max {max_length} characters)"
    
    return True, ""


def validate_positive_integer(value, field_name: str):
    """
    Validate that a value is a positive integer
    Returns (is_valid, error_message)
    """
    if value is None:
        return True, ""  # Optional field
    
    try:
        int_value = int(value)
        if int_value < 0:
            return False, f"{field_name} must be a positive number"
        return True, ""
    except (ValueError, TypeError):
        return False, f"{field_name} must be a valid number"


def validate_phone_with_normalize(phone: str):
    """
    Validate and normalize phone number
    Returns (is_valid, error_message, normalized_phone)
    """
    if not phone or not isinstance(phone, str):
        return False, "Phone number is required", None
    
    phone = phone.strip()
    
    # Remove common formatting characters
    normalized = re.sub(r'[\s\-\(\)\+]', '', phone)
    
    # Check if it's mostly digits
    if not re.match(r'^[0-9]{10,15}$', normalized):
        return False, "Phone number must be 10-15 digits", None
    
    return True, "", normalized


def validate_allowed_value(value: str, allowed_values: set, field_name: str):
    """
    Validate that a value is in the allowed set
    Returns (is_valid, error_message)
    """
    if not value:
        return True, ""  # Optional field
    
    if value not in allowed_values:
        return False, f"{field_name} must be one of: {', '.join(sorted(allowed_values))}"
    
    return True, ""


def validate_lead_name(name: str):
    """
    Validate lead name specifically
    Returns (is_valid, error_message, normalized_name)
    """
    if not name or not isinstance(name, str):
        return False, "Name is required", None
    
    name = name.strip()
    
    if not name:
        return False, "Name cannot be empty", None
    
    if len(name) < 2:
        return False, "Name must be at least 2 characters", None
    
    if len(name) > 255:
        return False, "Name is too long (max 255 characters)", None
    
    return True, "", name