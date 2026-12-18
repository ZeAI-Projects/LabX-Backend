import json
import logging
import uuid
from datetime import datetime, timezone

from fastapi import Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.events_schemas import (
    EventsEventListRequest,
    EventsRegistrationRequest,
    EventsSavedRequest,
)
from src.repository.events_repository import SavedEventsTableUnavailable
from src.service import events_service


logger = logging.getLogger(__name__)

MOCK_USER_ID = uuid.UUID("8e8f55d4-0f9c-4b79-86ea-0f59a4b99ded")


def events_success(status_code: int, message: str, data) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "status": status_code,
            "message": message,
            "data": data,
            "request_id": str(uuid.uuid4()),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )


def events_error(status_code: int, message: str, code: str, details=None) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "status": status_code,
            "message": message,
            "error": {
                "code": code,
                "details": {} if details is None else details,
            },
            "request_id": str(uuid.uuid4()),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )


async def list_events(
    request: Request,
    database: AsyncSession,
) -> JSONResponse:
    try:
        body = await request.json()
        parsed_request = EventsEventListRequest.model_validate(body)
    except json.JSONDecodeError:
        return events_error(422, "Request validation failed", "VALIDATION_ERROR")
    except ValidationError as exc:
        return events_error(
            422,
            "Request validation failed",
            "VALIDATION_ERROR",
            exc.errors(),
        )
    try:
        data, unsupported_fields = await events_service.list_events(
            database,
            parsed_request,
            MOCK_USER_ID,
        )
        message = "Events retrieved successfully"
        if unsupported_fields:
            message += "; unavailable schema fields or values: " + ", ".join(
                unsupported_fields
            )
        return events_success(
            status_code=200,
            message=message,
            data=data,
        )
    except events_service.UnsupportedEventFilters as exc:
        return events_error(
            status_code=422,
            message="One or more requested filters are not supported by the available database schema",
            code="VALIDATION_ERROR",
            details={"unsupported_filters": exc.filter_names},
        )
    except SavedEventsTableUnavailable as exc:
        return events_error(
            status_code=503,
            message="Saved-event listing is unavailable because its table and foreign keys are not verified",
            code="SCHEMA_NOT_AVAILABLE",
            details={"reason": str(exc)},
        )
    except Exception:
        logger.exception("Failed to retrieve Events list")
        return events_error(
            status_code=500,
            message="Unexpected server error",
            code="INTERNAL_SERVER_ERROR",
        )


async def get_event_details(
    event_uuid: uuid.UUID,
    database: AsyncSession,
) -> JSONResponse:
    try:
        details, unsupported_fields = await events_service.get_event_details(
            database,
            event_uuid,
            MOCK_USER_ID,
        )
        if details is None:
            return events_error(
                status_code=404,
                message="Event or requested resource was not found",
                code="NOT_FOUND",
            )
        message = "Event details retrieved successfully"
        if unsupported_fields:
            message += "; unavailable schema fields omitted: " + ", ".join(
                unsupported_fields
            )
        return events_success(
            status_code=200,
            message=message,
            data=details,
        )
    except SavedEventsTableUnavailable as exc:
        return events_error(
            status_code=503,
            message="Saved-event state is unavailable because its table and foreign keys are not verified",
            code="SCHEMA_NOT_AVAILABLE",
            details={"reason": str(exc)},
        )
    except Exception:
        logger.exception("Failed to retrieve Event details")
        return events_error(
            status_code=500,
            message="Unexpected server error",
            code="INTERNAL_SERVER_ERROR",
        )


async def register_event(
    request: Request,
    database: AsyncSession,
) -> JSONResponse:
    try:
        try:
            body = await request.json()
        except json.JSONDecodeError:
            return events_error(422, "Request validation failed", "VALIDATION_ERROR")
        try:
            parsed_request = EventsRegistrationRequest.model_validate(body)
        except ValidationError as exc:
            return events_error(
                422,
                "Request validation failed",
                "VALIDATION_ERROR",
                exc.errors(),
            )
        outcome, event_uuid = await events_service.register_event(
            database,
            parsed_request.event_uuid,
            MOCK_USER_ID,
        )
        status_code = 200 if outcome == "existing" else 201
        return events_success(
            status_code=status_code,
            message="registered",
            data={"event_uuid": str(event_uuid)},
        )
    except LookupError:
        return events_error(
            status_code=404,
            message="Event or requested resource was not found",
            code="NOT_FOUND",
        )
    except ValueError as exc:
        return events_error(
            status_code=409,
            message="Request conflicts with the event or registration state",
            code="CONFLICT",
            details={"guild_id": str(exc)},
        )
    except Exception:
        logger.exception("Failed to register user for Event")
        return events_error(
            status_code=500,
            message="Unexpected server error",
            code="INTERNAL_SERVER_ERROR",
        )


async def update_saved_event(
    request: Request,
    database: AsyncSession,
) -> JSONResponse:
    try:
        body = await request.json()
        parsed_request = EventsSavedRequest.model_validate(body)
    except json.JSONDecodeError:
        return events_error(
            status_code=422,
            message="Request validation failed",
            code="VALIDATION_ERROR",
        )
    except ValidationError as exc:
        return events_error(
            status_code=422,
            message="Request validation failed",
            code="VALIDATION_ERROR",
            details=exc.errors(),
        )
    try:
        is_saved, saved_at = await events_service.update_saved_event(
            database,
            parsed_request.event_uuid,
            MOCK_USER_ID,
            parsed_request.is_saved,
        )
        data = {
            "event_uuid": str(parsed_request.event_uuid),
            "is_saved": is_saved,
            "saved_at": saved_at.isoformat() if saved_at is not None else None,
        }
        return events_success(
            status_code=200,
            message="Saved state updated",
            data=data,
        )
    except LookupError:
        return events_error(
            status_code=404,
            message="Event or requested resource was not found",
            code="NOT_FOUND",
        )
    except SavedEventsTableUnavailable as exc:
        return events_error(
            status_code=503,
            message="Saved-event updates are unavailable because their table and foreign keys are not verified",
            code="SCHEMA_NOT_AVAILABLE",
            details={"reason": str(exc)},
        )
    except Exception:
        logger.exception("Failed to update saved Event state")
        return events_error(
            status_code=500,
            message="Unexpected server error",
            code="INTERNAL_SERVER_ERROR",
        )
