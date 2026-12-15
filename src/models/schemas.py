import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from pydantic import AliasChoices, BaseModel, ConfigDict, EmailStr, Field

from src.models.auth_model import UserRole


class EmployeeResponse(BaseModel):
    employee_id: uuid.UUID
    first_name: str
    last_name: str | None
    email: str
    salary: Decimal | None
    joining_date: date | None
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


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