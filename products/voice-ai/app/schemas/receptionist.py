from pydantic import BaseModel, Field
from typing import Optional


class ReceptionistBase(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    business_name: str = Field(min_length=1, max_length=255)
    phone_number: str = Field(min_length=7, max_length=40)
    campaign_id: int
    greeting: Optional[str] = Field(None, max_length=1000)
    default_language: str = "english"
    allowed_languages: list[str] = ["english", "tamil"]
    scenario: str = "general_msme"
    enabled: bool = True
    callback_enabled: bool = True
    appointment_enabled: bool = False
    human_handoff_enabled: bool = False
    human_transfer_number: Optional[str] = Field(None, max_length=40)
    business_hours: Optional[str] = Field(None, max_length=500)
    after_hours_message: Optional[str] = Field(None, max_length=1000)
    fallback_message: Optional[str] = Field(None, max_length=1000)


class ReceptionistCreate(ReceptionistBase):
    pass


class ReceptionistUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    business_name: Optional[str] = Field(None, min_length=1, max_length=255)
    phone_number: Optional[str] = Field(None, min_length=7, max_length=40)
    campaign_id: Optional[int] = None
    greeting: Optional[str] = Field(None, max_length=1000)
    default_language: Optional[str] = None
    allowed_languages: Optional[list[str]] = None
    scenario: Optional[str] = None
    enabled: Optional[bool] = None
    callback_enabled: Optional[bool] = None
    appointment_enabled: Optional[bool] = None
    human_handoff_enabled: Optional[bool] = None
    human_transfer_number: Optional[str] = Field(None, max_length=40)
    business_hours: Optional[str] = Field(None, max_length=500)
    after_hours_message: Optional[str] = Field(None, max_length=1000)
    fallback_message: Optional[str] = Field(None, max_length=1000)
