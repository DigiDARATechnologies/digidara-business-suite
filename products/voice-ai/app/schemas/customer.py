import re

from pydantic import BaseModel, Field, field_validator
from typing import Dict, Optional


def normalize_customer_phone(value: Optional[str]) -> Optional[str]:
    """Return the canonical 10-digit Indian mobile number for a customer."""
    if value is None or not value.strip():
        return None

    phone = value.strip()
    # Spreadsheet applications commonly serialize a 10-digit phone number as
    # a whole-number float. Existing records must remain readable.
    if re.fullmatch(r"\d{10}\.0", phone):
        phone = phone[:-2]
    if not re.fullmatch(r"\+?[\d\s().-]+", phone):
        raise ValueError("Phone number may contain only digits and phone formatting characters")

    digits = re.sub(r"\D", "", phone)
    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    elif len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    if len(digits) != 10:
        raise ValueError("Enter a valid 10-digit Indian phone number")
    return digits


def validate_customer_email(value: str) -> str:
    """Apply customer-email policy without silently correcting user input."""
    if value.lower().endswith(".cm"):
        raise ValueError("Enter a valid email address; '.cm' is not accepted")
    domain = value.rsplit("@", 1)[-1]
    top_level_domain = domain.rsplit(".", 1)[-1]
    if not re.fullmatch(r"[A-Za-z]{2,63}", top_level_domain):
        raise ValueError("Enter a valid email address with a letter-only domain suffix")
    return value

class CustomerBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, description="Customer name")
    email: str = Field(
        ..., 
        pattern=r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$",
        description="Customer email address"
    )
    # The live schema stores a customer phone in a NOT NULL column.  Keep the
    # API contract aligned with that invariant so an omitted value is rejected
    # by Pydantic as a clear 422 rather than failing later as a database 400.
    phone: str = Field(..., description="Customer phone number")
    language: Optional[str] = Field("english", description="Customer preferred language (e.g. 'english' or 'tamil')")
    investigated_course: Optional[str] = Field(None, description="Course name investigated by customer")
    internship_or_course: Optional[str] = Field(None, description="Whether it is an internship or a course")
    course_duration: Optional[str] = Field(None, description="Duration of the course")
    custom_fields: Optional[Dict[str, str]] = Field(None, description="Values for the tenant's custom customer fields, keyed by field key")

    @field_validator("language", mode="before")
    @classmethod
    def default_language(cls, value):
        return (str(value).strip().lower() or "english") if value is not None else "english"

    @field_validator("phone")
    @classmethod
    def normalize_phone(cls, value: Optional[str]) -> Optional[str]:
        return normalize_customer_phone(value)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return validate_customer_email(value)

class CustomerCreate(CustomerBase):
    pass

class CustomerUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100, description="Customer name")
    email: Optional[str] = Field(
        None, 
        pattern=r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$",
        description="Customer email address"
    )
    phone: Optional[str] = Field(None, description="Customer phone number")
    language: Optional[str] = Field(None, description="Customer preferred language (e.g. 'english' or 'tamil')")
    investigated_course: Optional[str] = Field(None, description="Course name investigated by customer")
    internship_or_course: Optional[str] = Field(None, description="Whether it is an internship or a course")
    course_duration: Optional[str] = Field(None, description="Duration of the course")
    custom_fields: Optional[Dict[str, str]] = Field(None, description="Values for the tenant's custom customer fields, keyed by field key")

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: Optional[str]) -> Optional[str]:
        return validate_customer_email(value) if value is not None else value

class CustomerResponse(BaseModel):
    """Customer data returned from storage, including legacy values."""
    id: int
    name: str
    email: str
    phone: Optional[str] = None
    language: Optional[str] = None
    investigated_course: Optional[str] = None
    internship_or_course: Optional[str] = None
    course_duration: Optional[str] = None
    custom_fields: Dict[str, str] = Field(default_factory=dict)
    source: str = Field("outbound", description="How this customer first reached the system: 'inbound' (called a receptionist DID) or 'outbound' (added manually, via a campaign sheet, or dialed as part of a campaign)")
    created_at: str

    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "id": 1,
                "name": "Jane Doe",
                "email": "jane.doe@example.com",
                "phone": "+1234567890",
                "language": "english",
                "source": "outbound",
                "created_at": "2026-06-03 00:00:00"
            }
        }
