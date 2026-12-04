"""Central Pydantic v2 request validation schemas with strict types and extra='forbid' (F-13)."""
from typing import Optional, Tuple
from flask import jsonify
from pydantic import BaseModel, ConfigDict, Field, ValidationError


class StrictSchema(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class LoginRequestSchema(StrictSchema):
    email: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=1, max_length=256)
    tenant_slug: Optional[str] = Field(default=None, max_length=100)


class MfaVerifyLoginSchema(StrictSchema):
    mfa_token: str = Field(min_length=10, max_length=2048)
    otp: Optional[str] = Field(default=None, max_length=12)
    recovery_code: Optional[str] = Field(default=None, max_length=32)


class MfaStepUpSchema(StrictSchema):
    otp: Optional[str] = Field(default=None, max_length=12)
    recovery_code: Optional[str] = Field(default=None, max_length=32)


class ContactRequestSchema(StrictSchema):
    name: Optional[str] = Field(default="N/A", max_length=150)
    email: str = Field(min_length=3, max_length=254)
    phone: str = Field(min_length=7, max_length=32)
    company: Optional[str] = Field(default="N/A", max_length=150)
    message: Optional[str] = Field(default="N/A", max_length=4000)


def validate_json(schema_cls, payload) -> Tuple[Optional[dict], Optional[tuple]]:
    """Validate payload against a StrictSchema. Returns (cleaned_dict, error_response_tuple)."""
    if not isinstance(payload, dict):
        return None, (jsonify({"success": False, "error": "Expected JSON object", "code": "INVALID_PAYLOAD"}), 400)
    try:
        model = schema_cls.model_validate(payload)
        return model.model_dump(), None
    except ValidationError as exc:
        fields = [str(err.get("loc", ("body",))[-1]) for err in exc.errors()]
        return None, (
            jsonify({
                "success": False,
                "error": "Validation failed for request payload.",
                "code": "VALIDATION_ERROR",
                "fields": fields[:10],
            }),
            400,
        )
