from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.core.enums import LinkStatus, RecommendationStatus


class ReferralLinkResponse(BaseModel):
    referral_token: str
    psychologist_id: int


class LinkByTokenRequest(BaseModel):
    referral_token: str = Field(min_length=1, max_length=255)


class PsychologistClientLinkCreate(BaseModel):
    client_id: int = Field(gt=0)


class PsychologistClientLinkUpdate(BaseModel):
    status: LinkStatus


class PsychologistClientLinkRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    psychologist_id: int
    client_id: int
    status: LinkStatus
    created_at: datetime
    disconnected_at: datetime | None = None


class PsychologistClientNoteCreate(BaseModel):
    client_id: int = Field(gt=0)
    note_text: str = Field(min_length=1)


class PsychologistClientNoteUpdate(BaseModel):
    note_text: str = Field(min_length=1)


class PsychologistClientNoteRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    psychologist_id: int
    client_id: int
    note_text: str
    updated_at: datetime


class TestRecommendationCreate(BaseModel):
    client_id: int = Field(gt=0)
    test_id: int = Field(gt=0)
    status: RecommendationStatus = RecommendationStatus.PENDING


class TestRecommendationUpdate(BaseModel):
    status: RecommendationStatus


class TestRecommendationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    psychologist_id: int
    client_id: int
    test_id: int
    status: RecommendationStatus
    created_at: datetime
    completed_at: datetime | None = None