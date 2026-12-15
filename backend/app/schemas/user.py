from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.core.enums import UserRole


class UserBaseSchema(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=255)
    role: UserRole


class UserCreate(UserBaseSchema):
    password: str = Field(min_length=6, max_length=128)
    invite_token: str | None = Field(default=None, max_length=255)


class UserUpdate(BaseModel):
    email: EmailStr | None = None
    full_name: str | None = Field(default=None, min_length=1, max_length=255)


class UserRead(UserBaseSchema):
    model_config = ConfigDict(from_attributes=True)

    id: int
    referral_token: str | None = None
    created_at: datetime
    avatar_key: str | None = None