import logging
import re
import uuid
from datetime import datetime, timedelta, timezone
from json import JSONDecodeError
from typing import Any, TypeVar
from collections.abc import Mapping
 
import httpx
import jwt
from fastapi import Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession
 
from config import get_settings
from src.models.profile_model import User, UserRole
from src.repository import auth_repository
 
 
logger = logging.getLogger(__name__)
RequestSchema = TypeVar("RequestSchema", bound=BaseModel)


def get_or_create_request_id(request: Request) -> uuid.UUID:
    """Return the request's UUID, creating and storing one when absent."""
    request_id = getattr(request.state, "request_id", None)
    if not isinstance(request_id, uuid.UUID):
        request_id = uuid.uuid4()
        request.state.request_id = request_id
    return request_id
 
async def read_json_body(
    request: Request,
) -> tuple[object | None, str | None]:
    """Read a JSON request body, returning a client-facing parse error if invalid."""
    try:
        return await request.json(), None
    except (JSONDecodeError, UnicodeDecodeError):
        return None, "Request body must contain valid JSON"
 
 
def validate_request_model(
    payload: object,
    schema: type[RequestSchema],
) -> tuple[RequestSchema | None, str | None]:
    """Validate a parsed request body against its Pydantic schema."""
    try:
        return schema.model_validate(payload), None
    except ValidationError as exc:
        errors = exc.errors(include_input=False)
        details = "; ".join(
            f"{'.'.join(str(part) for part in error['loc'])}: {error['msg']}"
            for error in errors
        )
        return None, details or "Request body is invalid"
 
 
class SupabaseAuthError(Exception):
    """Represent an error returned by the Supabase authentication service."""
 
    def __init__(self, status_code: int, message: str) -> None:
        """Create an authentication error with its HTTP status and message."""
        try:
            super().__init__(message)
            self.status_code = status_code
            self.message = message
        except Exception:
            logger.exception("Failed to initialize Supabase authentication error")
            raise
 
 
def _supabase_headers() -> dict[str, str]:
    """Build the headers required for Supabase authentication requests."""
    settings = get_settings()
    return {
        "apikey": settings.supabase_publishable_key,
        "Authorization": f"Bearer {settings.supabase_publishable_key}",
        "Content-Type": "application/json",
    }
 
 
def _supabase_base_url() -> str:
    """Return the Supabase base URL without its optional REST API suffix."""
    base_url = str(get_settings().supabase_url).rstrip("/")
    rest_api_suffix = "/rest/v1"
    if base_url.endswith(rest_api_suffix):
        return base_url[: -len(rest_api_suffix)]
    return base_url
 
 
async def supabase_request(
    method: str,
    path: str,
    *,
    json: dict[str, Any] | None = None,
    authorization: str | None = None,
) -> dict[str, Any]:
    """Send a request to Supabase and return its JSON response."""
    try:
        headers = _supabase_headers()
        if authorization:
            headers["Authorization"] = authorization
 
        async with httpx.AsyncClient(timeout=15.0) as client:
            try:
                response = await client.request(
                    method,
                    f"{_supabase_base_url()}{path}",
                    headers=headers,
                    json=json,
                )
            except httpx.RequestError as exc:
                raise SupabaseAuthError(
                    503,
                    "Authentication service unavailable",
                ) from exc
 
        if response.status_code >= 400:
            payload = response.json() if response.content else {}
            message = (
                payload.get("msg")
                or payload.get("error_description")
                or payload.get("message")
            )
            raise SupabaseAuthError(
                response.status_code,
                message or "Authentication request failed",
            )
        if not response.content:
            return {}
        return response.json()
    except SupabaseAuthError:
        raise
    except Exception:
        logger.exception("Supabase authentication request failed")
        raise
 
 
def derive_username(full_name: str) -> str:
    """Normalize a full name into a username candidate."""
    try:
        normalized = re.sub(r"[^a-z0-9]+", ".", full_name.lower()).strip(".")
        return normalized[:80] or "labx.user"
    except Exception:
        logger.exception("Failed to derive username")
        raise
 
 
async def generate_unique_username(
    database: AsyncSession,
    full_name: str,
) -> str:
    """Generate an available username for a new user."""
    try:
        base_username = derive_username(full_name)
        candidate = base_username
        if not await auth_repository.username_exists(database, candidate):
            return candidate
 
        for _ in range(10):
            suffix = uuid.uuid4().hex[:6]
            candidate = f"{base_username[:93]}.{suffix}"
            if not await auth_repository.username_exists(database, candidate):
                return candidate
        raise RuntimeError("Unable to generate a unique username")
    except Exception:
        logger.exception("Failed to generate a unique username")
        raise
 
 
def role_name(role: UserRole) -> str:
    """Return the serialized name of a user role."""
    value = getattr(role, "value", role)
    return str(value).lower()
 
 
def profile(user: User) -> dict[str, str]:
    """Create the public profile fields returned to authenticated clients."""
    return {
        "email": user.email,
        "user_name": user.username,
        "full_name": user.name,
        "role": role_name(user.role),
    }
 
 
def session_tokens(user: User) -> dict[str, Any]:
    """Create app tokens and user details from the current database record."""
    settings = get_settings()
    payload = {
        "user_id": str(user.id),
        "user_name": user.username,
        "full_name": user.name,
        "email": user.email,
        "role": role_name(user.role),
    }
    return {
        "access_token": get_jwt(
            payload,
            timedelta(minutes=settings.access_token_expire_minutes),
            "access",
        ),
        "refresh_token": get_jwt(
            payload,
            timedelta(minutes=settings.refresh_token_expire_minutes),
            "refresh",
        ),
        "user_details": profile(user),
    }
 
 
def get_jwt(
    payload: dict[str, Any],
    expires_delta: timedelta,
    token_type: str,
) -> str:
    """Create a signed JWT with the requested lifetime and token type."""
    if expires_delta <= timedelta(0):
        raise ValueError("JWT lifetime must be positive")
 
    issued_at = datetime.now(timezone.utc)
    claims = {
        **payload,
        "iat": issued_at,
        "exp": issued_at + expires_delta,
        "token_type": token_type,
    }
    settings = get_settings()
    return jwt.encode(
        claims,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
 
 
def verify_jwt(token: str) -> dict[str, Any]:
    """Decode an application JWT and validate its signature, expiry, and type."""
    try:
        settings = get_settings()
        claims = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
        if claims.get("token_type") not in {"access", "refresh"}:
            raise ValueError("Invalid token type")
       
        return claims
   
    except Exception as exc:
        logger.exception("Failed to verify JWT")
        raise ValueError("Invalid or expired token") from exc
 
 
def send_error_response(
    status_code: int,
    message: str,
    error: str,
    error_code: str,
) -> JSONResponse:
    """Create a consistent API error response."""
    return JSONResponse(
        status_code=status_code,
        content={
            "status": status_code,
            "message": message,
            "error": error,
            "request_id": str(uuid.uuid4()),
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "error_code": error_code,
        },
    )
 
 
def send_error_response(
    status_code: int,
    message: str,
    error: str,
    error_code: str,
) -> JSONResponse:
    """Create a consistent API error response."""
    return JSONResponse(
        status_code=status_code,
        content={
            "status": status_code,
            "message": message,
            "error": error,
            "request_id": str(uuid.uuid4()),
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "error_code": error_code,
        },
    )

def log_sanitized_exception(
    logger: logging.Logger,
    operation: str,
    request_id: str | uuid.UUID,
    exception: BaseException,
) -> None:
    """Log exception type context and its traceback without exposing it to clients."""
    cause = exception.__cause__
    logger.error(
        "%s failed request_id=%s exception_type=%s cause_type=%s",
        operation,
        request_id,
        type(exception).__name__,
        type(cause).__name__ if cause is not None else "None",
        exc_info=(type(exception), exception, exception.__traceback__),
    )


def is_valid_uuid(value: str) -> bool:
    """Return whether a string can be parsed as a UUID."""
    try:
        uuid.UUID(value)
        return True
    except ValueError:
        return None


def utc_timestamp() -> str:
    """Return the current UTC time in the API timestamp format."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace(
        "+00:00",
        "Z",
    )


def send_response(
    status_code: int = status.HTTP_200_OK,
    status_message: str = "Success",
    data: Any | None = None,
) -> JSONResponse:
    """Build the legacy status_code/status_message response envelope."""
    return JSONResponse(
        status_code=status_code,
        content={
            "status_code": status_code,
            "status_message": status_message,
            "data": data,
        },
    )
 
 
def send_auth_response(
    status_code: int,
    message: str,
    data=None,
    error: str | None = None,
) -> JSONResponse:
    content: dict[str, object] = {
        "status": status_code,
        "message": message,
        "data": data,
        "request_id": str(uuid.uuid4()),
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }
    if error is not None:
        content["error"] = error
    return JSONResponse(status_code=status_code, content=content)
 
 
def send_error_response(
    status_code: int,
    message: str,
    error: str,
    error_code: str,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "status_code": status_code,
            "message": message,
            "data": None,
            "request_id": str(uuid.uuid4()),
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "error": error,
            "error_code": error_code,
        },
    )


def send_api_error_response(
    status_code: int,
    message: str,
    error: str,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    """Build the shared standardized API error response envelope."""
    return JSONResponse(
        status_code=status_code,
        headers=headers,
        content={
            "status": status_code,
            "message": message,
            "error": error,
            "request_id": str(uuid.uuid4()),
            "timestamp": utc_timestamp(),
        },
    )

def send_error_response(
    status_code: int,
    message: str,
    error: str,
    error_code: str | None = None,
) -> JSONResponse:
    """Build the standardized response for unexpected API errors."""

    response = {
        "status": status_code,
        "message": message,
        "error": error,
        "request_id": str(uuid.uuid4()),
        "timestamp": utc_timestamp(),
    }

    if error_code is not None:
        response["error_code"] = error_code

    return JSONResponse(
        status_code=status_code,
        content=response,
    )
