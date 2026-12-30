
"""Thin Dashboard HTTP handlers."""

import logging
import uuid
from typing import Any
from uuid import UUID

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
from src.service import dashboard_service
from src.utils.helper_utils import (
    send_api_error_response,
    utc_timestamp,
)


logger = logging.getLogger(__name__)


def _success_response(
    status_code: int,
    data: object,
) -> JSONResponse:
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
    user_id: UUID,
) -> JSONResponse:
    """
    Retrieve the authenticated founder's Dashboard.

    The authenticated user UUID is received from the route.
    JWT verification is handled by the authentication dependency.
    """

    try:
        # 1. Validate Dashboard query parameters.
        query_params = dict(request.query_params)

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

        # 2. Retrieve Dashboard data for the authenticated founder.
        dashboard: dict[str, Any] | None = (
            await dashboard_service.get_dashboard(
                database=database,
                user_id=user_id,
                roadmap_uuid=validated_request.roadmap_uuid,
            )
        )

        # 3. Handle missing Dashboard data.
        if dashboard is None:
            return _error_response(
                http_status.HTTP_404_NOT_FOUND,
                "Not Found",
                (
                    "No dashboard data was found for the supplied roadmap_uuid"
                    if validated_request.roadmap_uuid is not None
                    else "No dashboard data was found for the authenticated user"
                ),
            )

        # 4. Validate Dashboard response.
        validated_data = DashboardDashboardData.model_validate(
            dashboard
        )

        # 5. Return successful response.
        return _success_response(
            http_status.HTTP_200_OK,
            validated_data,
        )

    except DashboardForbiddenError:
        logger.warning(
            "Dashboard access denied for user %s",
            user_id,
        )

        return _error_response(
            http_status.HTTP_403_FORBIDDEN,
            "Forbidden",
            "Dashboard access is restricted to Founders",
        )

    except DashboardConnectivityError:
        logger.exception(
            "Dashboard database endpoint is unreachable for user %s",
            user_id,
        )

        return _error_response(
            http_status.HTTP_503_SERVICE_UNAVAILABLE,
            "Service Unavailable",
            "The Dashboard database service is currently unavailable",
        )

    except DashboardRepositoryError:
        logger.exception(
            "Dashboard repository operation failed for user %s",
            user_id,
        )

        return _error_response(
            http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Internal Server Error",
            "An error occurred while retrieving Dashboard data",
        )

    except Exception:
        logger.exception(
            "Unexpected error while retrieving Dashboard for user %s",
            user_id,
        )

        return _error_response(
            http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Internal Server Error",
            "An unexpected error occurred while retrieving Dashboard",
        )