from typing import TypedDict

from pydantic import EmailStr, TypeAdapter, ValidationError

from src.models.auth_model import UserRole

_EMAIL_ADAPTER = TypeAdapter(EmailStr)


class RegistrationPayload(TypedDict):
    full_name: str
    role: UserRole
    email: str
    password: str
    remember_me: bool


def validate_role(role: str) -> str | None:
    try:
        UserRole(role.upper())
    except ValueError:
        allowed_roles = ", ".join(user_role.value for user_role in UserRole)
        return f"Role must be one of: {allowed_roles}"
    return None


def validate_bearer_refresh_token(authorization: str) -> str | None:
    if not authorization.lower().startswith("bearer "):
        return None
    refresh_token = authorization.split(" ", 1)[1].strip()
    return refresh_token or None


def validate_registration(
    payload: object,
) -> RegistrationPayload | str:
    if not isinstance(payload, dict):
        return "Request body must be a JSON object"

    full_name = payload.get("full_name")
    if not isinstance(full_name, str):
        return "Full name is required and must be a string"
    if not full_name.strip():
        return "Full name is required"
    if len(full_name) > 200:
        return "Full name must be at most 200 characters"

    role = payload.get("role")
    print(role,'role outside validate_role')
    if not isinstance(role, str):
        return "Role is required and must be a string"
    role_error = validate_role(role)
    if role_error is not None:
        return role_error

    email = payload.get("email")
    if not isinstance(email, str):
        return "Email is required and must be a string"
    try:
        normalized_email = str(_EMAIL_ADAPTER.validate_python(email))
    except ValidationError:
        return "Email must be a valid email address"

    password = payload.get("password")
    if password is None:
        password = payload.get("hashed_password")
    if not isinstance(password, str) or not password:
        return "Password is required and must be a non-empty string"

    remember_me = payload.get("remember_me")
    if not isinstance(remember_me, bool):
        return "Remember me is required and must be a boolean"

    return {
        "full_name": full_name,
        "role": UserRole(role.upper()),
        "email": normalized_email,
        "password": password,
        "remember_me": remember_me,
    }
 