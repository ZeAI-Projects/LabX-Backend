import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from datetime import datetime

from pydantic import AliasChoices, BaseModel, ConfigDict, EmailStr, Field

from src.models.auth_model import UserRole


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(
        min_length=1,
        validation_alias=AliasChoices("password", "hashed_password"),
        description="Hashed password supplied by the client.",
    )


class VerifyOtpRequest(BaseModel):
    email: EmailStr
    otp: str = Field(pattern=r"^[0-9]{1,10}$")


class SendOtpRequest(BaseModel):
    email: EmailStr


class ForgetPasswordRequest(BaseModel):
    email: EmailStr
    otp: str = Field(pattern=r"^[0-9]{1,10}$")
    new_password: str = Field(min_length=8)

    model_config = ConfigDict(extra="forbid")


class AuthUserProfile(BaseModel):
    email: str
    user_name: str
    full_name: str
    role: UserRole

    model_config = ConfigDict(from_attributes=True)


class AuthTokenData(BaseModel):
    access_token: str
    refresh_token: str
    user_details: AuthUserProfile


class RegistrationData(BaseModel):
    access_token: str
    refresh_token: str
    user_details: AuthUserProfile


class AuthEnvelope(BaseModel):
    status: int
    message: str
    data: dict[str, Any] | None
    request_id: uuid.UUID
    timestamp: str
    error: str | None = None


class RegistrationResponse(BaseModel):
    status: int
    message: str
    data: RegistrationData | None
    request_id: uuid.UUID
    timestamp: str
    error: str | None = None


class LoginResponse(BaseModel):
    status: int
    message: str
    data: AuthTokenData | None
    request_id: uuid.UUID
    timestamp: str
    error: str | None = None


class VerifyOtpResponse(BaseModel):
    status: int
    message: str
    data: dict[str, Any]
    request_id: uuid.UUID
    timestamp: str
    error: str | None = None


class RefreshTokenResponse(BaseModel):
    status: int
    message: str
    data: AuthTokenData | None
    request_id: uuid.UUID
    timestamp: str
    error: str | None = None


class AchievementItem(BaseModel):
    achievement_uuid: uuid.UUID
    achievement_name: str
    description: str
    status: str
    achievement_requirement: str
    current_progress: float
    target_progress: float
    progress_percentage: float
    progress_unit: str
    earned_at: datetime | None = None
    category: str | None = None


class AchievementKPI(BaseModel):
    labx_points: int
    total_earned_badges: int
    total_unearned_badges: int


class AchievementPagination(BaseModel):
    page: int
    limit: int
    total_count: int
    total_pages: int


# Central schema exports. Feature modules remain compatibility imports.
from src.models.common_schemas import *  # noqa: F403
from src.models.filter_schemas import *  # noqa: F403
from src.models.leaderboard_schemas import *  # noqa: F403
from src.models.passport_schemas import *  # noqa: F403
from src.models.profile_schemas import *  # noqa: F403