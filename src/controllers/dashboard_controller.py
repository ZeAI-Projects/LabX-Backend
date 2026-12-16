import logging
import uuid
from typing import Any

from fastapi import status as http_status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from src.exceptions import (
    DashboardConnectivityError,
    DashboardForbiddenError,
    DashboardRepositoryError,
)
from src.models.dashboard_schemas import DashboardDashboardData
from src.services import dashboard_service
from src.utils.helper_utils import send_api_error_response, utc_timestamp


logger = logging.getLogger(__name__)
MOCK_USER_ID = uuid.UUID("8e8f55d4-0f9c-4b79-86ea-0f59a4b99ded")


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
    database: AsyncSession,
    roadmap_uuid: str | None = None,
) -> JSONResponse:
    """Validate Dashboard inputs and return the Dashboard response."""
    try:
        selected_roadmap: uuid.UUID | None = None

        if roadmap_uuid is not None:
            try:
                selected_roadmap = uuid.UUID(roadmap_uuid)
            except (ValueError, AttributeError, TypeError):
                return _error_response(
                    http_status.HTTP_400_BAD_REQUEST,
                    "Bad Request",
                    "roadmap_uuid must be a valid UUID",
                )

        dashboard: dict[str, Any] | None = await dashboard_service.get_dashboard(
            database,
            MOCK_USER_ID,
            selected_roadmap,
        )

        if dashboard is None:
            return _error_response(
                http_status.HTTP_404_NOT_FOUND,
                "Not Found",
                (
                    "No dashboard data was found for the supplied roadmap_uuid"
                    if selected_roadmap is not None
                    else "No dashboard data was found for the configured user"
                ),
            )

        validated_data = DashboardDashboardData.model_validate(dashboard)
        return _success_response(
            http_status.HTTP_200_OK,
            validated_data,
        )

    except DashboardForbiddenError:
        logger.warning("Dashboard access denied for configured user %s", MOCK_USER_ID)
        return _error_response(
            http_status.HTTP_403_FORBIDDEN,
            "Forbidden",
            "Dashboard access is restricted to Founders",
        )

    except DashboardConnectivityError:
        logger.exception("Dashboard database endpoint is unreachable")
        return _error_response(
            http_status.HTTP_503_SERVICE_UNAVAILABLE,
            "Service Unavailable",
            "The Dashboard database service is currently unavailable",
        )

    except DashboardRepositoryError:
        logger.exception("Dashboard repository operation failed")
        return _error_response(
            http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Internal Server Error",
            "An error occurred while retrieving Dashboard data",
        )

    except Exception:
        logger.exception("Unexpected error while retrieving Dashboard")
        return _error_response(
            http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Internal Server Error",
            "An unexpected error occurred while retrieving Dashboard",
        )
