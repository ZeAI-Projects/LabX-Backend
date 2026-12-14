import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class EmployeeResponse(BaseModel):
    employee_id: uuid.UUID
    first_name: str
    last_name: str | None
    email: str
    salary: Decimal | None
    joining_date: date | None
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=1, max_length=200)
    role: uuid.UUID
    email: EmailStr
    password: str = Field(min_length=1)
    remember_me: bool


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)


class VerifyOtpRequest(BaseModel):
    email: EmailStr
    otp: str = Field(pattern=r"^[0-9]{1,10}$")


class AuthUserProfile(BaseModel):
    email: str
    user_name: str
    full_name: str
    role: str

    model_config = ConfigDict(from_attributes=True)


class AuthTokenData(BaseModel):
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
    data: AuthTokenData | dict[str, Any] | None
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