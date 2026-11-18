"""Strict request schemas for security-sensitive write endpoints.

Every schema forbids unknown fields and enforces JSON types, so a crafted body
(e.g. ``{"email": 123}`` or ``{"password": {"$ne": ""}}``) is rejected with a
400 before it reaches business logic. Length limits here are generous outer
bounds; the friendly, field-specific rules stay in the route handlers.
"""

from typing import Annotated, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr


Short = Annotated[StrictStr, Field(max_length=254)]
Secret = Annotated[StrictStr, Field(max_length=1024)]


class StrictBody(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LoginRequest(StrictBody):
    email: Short = ""
    password: Secret = ""
    login_type: Optional[Short] = None
    tenant_slug: Optional[Short] = None


class VerifyOtpRequest(StrictBody):
    challenge_id: Union[Short, StrictInt] = ""
    otp: Union[Annotated[StrictStr, Field(max_length=32)], StrictInt] = ""


class ResendOtpRequest(StrictBody):
    challenge_id: Union[Short, StrictInt] = ""


class SignupRequest(StrictBody):
    organization_name: Short = ""
    full_name: Short = ""
    email: Short = ""
    phone: Short = ""
    password: Secret = ""
    password_confirmation: Secret = ""
    accepted_terms: StrictBool = False


class ChangePasswordRequest(StrictBody):
    current_password: Secret = ""
    new_password: Secret = ""
    new_password_confirmation: Optional[Secret] = None


class AccountTokenCompleteRequest(StrictBody):
    token: Annotated[StrictStr, Field(max_length=200)] = ""
    password: Optional[Secret] = None
    password_confirmation: Optional[Secret] = None


class EmployeeCreateRequest(BaseModel):
    # The employee form evolves with tenant configuration, so unknown keys are
    # ignored (the handler whitelists columns) but known fields are typed.
    model_config = ConfigDict(extra="ignore")

    name: Short = ""
    phone: Short = ""
    email: Short = ""
    password: Secret = ""
    confirm_password: Secret = ""
    branch: Optional[Short] = None
    department: Optional[Short] = None
    role: Optional[Short] = None
    login_id: Optional[Short] = None
    avatar_color: Optional[Annotated[StrictStr, Field(max_length=32)]] = None
