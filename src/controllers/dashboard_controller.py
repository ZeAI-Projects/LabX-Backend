
import logging
import uuid
from typing import Any

from fastapi import Request, status as http_status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from src.exceptions import (
    DashboardConnectivityError,
    DashboardForbiddenError,
    DashboardRepositoryError,
)
from src.models.dashboard_schemas import (
    DashboardDashboardData,
    DashboardRequest,
)
from src.services import dashboard_service
from src.utils.helper_utils import send_api_error_response, utc_timestamp


logger = logging.getLogger(__name__)

MOCK_USER_ID = uuid.UUID("31b3e1f7-b781-49d9-9139-8bc18d336eaa")


def _success_response(status_code: int, data: object) -> JSONResponse:
    """Build the Dashboard API success response."""
    return JSONResponse(
        status_code=status_code,
        content={
            "status": status_code,
            "message": "Dashboard retrieved successfully",
            "data": jsonable_encoder(data),
            "request_id": str(uuid.uuid4()),
            "timestamp": utc_timestamp(),
        },
    )


def _error_response(
    status_code: int,
    message: str,
    error: str,
) -> JSONResponse:
    """Build the standardized Dashboard API error response."""
    return send_api_error_response(
        status_code=status_code,
        message=message,
        error=error,
    )


async def get_dashboard(
    request: Request,
    database: AsyncSession,
) -> JSONResponse:
    """Validate Dashboard inputs and return the Dashboard response."""

    try:
        # Extract query parameters from the request.
        query_params = dict(request.query_params)

        # Validate the extracted request payload.
        try:
            validated_request = DashboardRequest.model_validate(
                query_params
            )
        except ValidationError as exc:
            return _error_response(
                http_status.HTTP_400_BAD_REQUEST,
                "Bad Request",
                str(exc.errors()),
            )

        # Retrieve Dashboard data using the configured mock user.
        dashboard: dict[str, Any] | None = (
            await dashboard_service.get_dashboard(
                database,
                MOCK_USER_ID,
                validated_request.roadmap_uuid,
            )
        )

        if dashboard is None:
            return _error_response(
                http_status.HTTP_404_NOT_FOUND,
                "Not Found",
                (
                    "No dashboard data was found for the supplied roadmap_uuid"
                    if validated_request.roadmap_uuid is not None
                    else "No dashboard data was found for the configured user"
                ),
            )

        # Validate the Dashboard response.
        validated_data = DashboardDashboardData.model_validate(
            dashboard
        )

        return _success_response(
            http_status.HTTP_200_OK,
            validated_data,
        )

    except DashboardForbiddenError:
        logger.warning(
            "Dashboard access denied for configured user %s",
            MOCK_USER_ID,
        )
        return _error_response(
            http_status.HTTP_403_FORBIDDEN,
            "Forbidden",
            "Dashboard access is restricted to Founders",
        )

    except DashboardConnectivityError:
        logger.exception(
            "Dashboard database endpoint is unreachable"
        )
        return _error_response(
            http_status.HTTP_503_SERVICE_UNAVAILABLE,
            "Service Unavailable",
            "The Dashboard database service is currently unavailable",
        )

    except DashboardRepositoryError:
        logger.exception(
            "Dashboard repository operation failed"
        )
        return _error_response(
            http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Internal Server Error",
            "An error occurred while retrieving Dashboard data",
        )

    except Exception:
        logger.exception(
            "Unexpected error while retrieving Dashboard"
        )
        return _error_response(
            http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Internal Server Error",
            "An unexpected error occurred while retrieving Dashboard",
        )
