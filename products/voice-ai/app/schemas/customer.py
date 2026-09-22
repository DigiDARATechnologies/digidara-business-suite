import re

from pydantic import BaseModel, Field, field_validator
from typing import Optional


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

class CustomerBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, description="Customer name")
    email: str = Field(
        ..., 
        pattern=r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$",
        description="Customer email address"
    )
    phone: Optional[str] = Field(None, description="Customer phone number")
    language: Optional[str] = Field(None, description="Customer preferred language (e.g. 'english' or 'tamil')")
    investigated_course: Optional[str] = Field(None, description="Course name investigated by customer")
    internship_or_course: Optional[str] = Field(None, description="Whether it is an internship or a course")
    course_duration: Optional[str] = Field(None, description="Duration of the course")

    @field_validator("phone")
    @classmethod
    def normalize_phone(cls, value: Optional[str]) -> Optional[str]:
        return normalize_customer_phone(value)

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

class CustomerResponse(CustomerBase):
    id: int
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
