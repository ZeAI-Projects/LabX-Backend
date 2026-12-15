"""Shared errors and response envelopes for the versioned API."""

import logging
from datetime import datetime, timezone
from http import HTTPStatus
from typing import Any
from uuid import uuid4

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException


class ApiError(Exception):
    """Represent a safe, client-facing business or validation error."""

    def __init__(self, status: int, error: str):
        super().__init__(error)
        self.status = status
        self.error = error


class FounderNotFound(Exception):
    """The verified account is not an active founder for a query operation."""


class QueryValidationError(Exception):
    """Safe field errors shared by Leaderboard and Filter validation."""

    def __init__(self, details: list[dict[str, str]]):
        super().__init__("Invalid request.")
        self.details = details


class InvalidFilterQuery(QueryValidationError):
    """A query selects a value outside the caller's permitted choices."""

    def __init__(self, field: str, reason: str):
        super().__init__([{"field": field, "reason": reason}])


class InvalidDomain(QueryValidationError):
    """A leaderboard query contains an unavailable roadmap domain."""

    def __init__(self):
        super().__init__([{"field": "domain", "reason": "Select only eligible roadmap domains."}])


def utc_now() -> datetime:
    """Return an aware UTC timestamp."""
    return datetime.now(timezone.utc)


def envelope(request: Request, status: int, message: str, data: Any) -> dict:
    """Wrap successful responses using the supplied Swagger contract."""
    return {
        "status": status,
        "message": message,
        "data": data,
        "request_id": str(getattr(request.state, "request_id", uuid4())),
        "timestamp": utc_now().isoformat(),
    }


def error_response(request: Request, status: int, error: str) -> JSONResponse:
    """Return a consistent error without including input values or internal details."""
    payload = envelope(request, status, HTTPStatus(status).phrase, None)
    payload.pop("data")
    payload["error"] = error
    headers = {"WWW-Authenticate": "Bearer"} if status == 401 else None
    return JSONResponse(payload, status_code=status, headers=headers)


def query_contract(request: Request) -> str | None:
    """Select the established response contract from the resolved operation ID."""
    operation = getattr(request.scope.get("route"), "operation_id", None)
    return {"getLeaderboard": "leaderboard", "getFilterOptions": "filter options"}.get(operation)


def query_error_response(
    request: Request,
    status: int,
    code: str,
    message: str,
    details: list[dict[str, str]] | None = None,
) -> JSONResponse:
    """Build the string-status error envelope used by Leaderboard and Filter."""
    payload = envelope(request, status, message, None)
    payload.pop("data")
    payload["status"] = "error"
    payload["error"] = {"code": code, "details": details or []}
    return JSONResponse(
        payload,
        status_code=status,
        headers={"WWW-Authenticate": "Bearer"} if status == 401 else None,
    )


def unexpected_error_response(request: Request, exc: Exception) -> JSONResponse:
    """Log a trace ID and exception type without exposing SQL or credentials."""
    logging.getLogger(__name__).error(
        "Request %s failed (%s)", getattr(request.state, "request_id", None), type(exc).__name__
    )
    contract = query_contract(request)
    if contract:
        return query_error_response(request, 500, "INTERNAL_SERVER_ERROR", f"Unable to retrieve {contract}.")
    return error_response(request, 500, "An unexpected server error occurred.")


async def query_validation_error_handler(request: Request, exc: QueryValidationError) -> JSONResponse:
    """Translate domain and repeated-parameter validation to the query API contract."""
    return query_error_response(request, 400, "INVALID_QUERY_PARAMETER", "Invalid request.", exc.details)


async def founder_not_found_handler(request: Request, exc: FounderNotFound) -> JSONResponse:
    """Require an active founder for the shared query APIs."""
    return query_error_response(request, 401, "UNAUTHORIZED", "A valid founder access token is required.")


async def api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
    """Translate application errors into their intended HTTP status."""
    if query_contract(request):
        if exc.status in (401, 403):
            return await founder_not_found_handler(request, FounderNotFound())
        return unexpected_error_response(request, exc)
    return error_response(request, exc.status, exc.error)


async def validation_error_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    """Hide submitted values while identifying invalid field locations."""
    contract = query_contract(request)
    if contract:
        details = [
            {
                "field": str(issue["loc"][1])
                if contract == "leaderboard"
                else ".".join(str(part) for part in issue["loc"][1:]),
                "reason": issue["msg"],
            }
            for issue in exc.errors()
        ]
        return query_error_response(request, 400, "INVALID_QUERY_PARAMETER", "Invalid request.", details)
    fields = [".".join(str(part) for part in item["loc"]) for item in exc.errors()]
    return error_response(request, 422, "Invalid fields: " + ", ".join(fields))


async def http_error_handler(request: Request, exc: HTTPException) -> JSONResponse:
    """Normalize framework errors such as malformed multipart requests."""
    if query_contract(request):
        return unexpected_error_response(request, exc)
    return error_response(request, exc.status_code, str(exc.detail))
