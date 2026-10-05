from pydantic import BaseModel, Field
from typing import Literal, Optional

class CampaignBase(BaseModel):
    campaign_name: str = Field(..., min_length=1, max_length=255, description="Name of the campaign")
    objective: str = Field(..., min_length=1, description="Campaign objective details")
    ai_prompt: str = Field(..., min_length=1, description="Instructions/Prompt for the AI agent")
    call_direction: Literal["inbound", "outbound", "both"] = Field(
        "outbound", description="inbound answers calls to phone_number; outbound dials from it; both does both",
    )
    phone_number: Optional[str] = Field(
        None, max_length=30, description="One of this tenant's own numbers (GET /campaigns/phone-numbers)",
    )

class CampaignCreate(CampaignBase):
    pass

class CampaignUpdate(BaseModel):
    campaign_name: Optional[str] = Field(None, min_length=1, max_length=255, description="Name of the campaign")
    objective: Optional[str] = Field(None, min_length=1, description="Campaign objective details")
    ai_prompt: Optional[str] = Field(None, min_length=1, description="Instructions/Prompt for the AI agent")
    call_direction: Optional[Literal["inbound", "outbound", "both"]] = None
    phone_number: Optional[str] = Field(None, max_length=30)

class CampaignResponse(CampaignBase):
    id: int

    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "id": 1,
                "campaign_name": "Summer Outbound Sales",
                "objective": "Follow up with interested leads from last month",
                "ai_prompt": "You are a friendly customer success manager calling to offering a discount..."
            }
        }