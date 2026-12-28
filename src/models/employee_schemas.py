"""Compatibility exports for consolidated authentication schemas."""

from src.models.schemas import (
    AuthEnvelope,
    AuthTokenData,
    AuthUserProfile,
    ForgetPasswordRequest,
    LoginRequest,
    LoginResponse,
    RefreshTokenResponse,
    RegistrationData,
    RegistrationResponse,
    SendOtpRequest,
    VerifyOtpRequest,
    VerifyOtpResponse,
)

__all__ = [
    "AuthEnvelope",
    "AuthTokenData",
    "AuthUserProfile",
    "ForgetPasswordRequest",
    "LoginRequest",
    "LoginResponse",
    "RefreshTokenResponse",
    "RegistrationData",
    "RegistrationResponse",
    "SendOtpRequest",
    "VerifyOtpRequest",
    "VerifyOtpResponse",
]
