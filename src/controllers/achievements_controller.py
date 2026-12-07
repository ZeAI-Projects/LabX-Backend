"""HTTP controllers and dependency seams for Achievements endpoints."""

import logging
from datetime import datetime, timezone
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from database import get_database
from src.models.achievement_schemas import (
    AchievementDetailResponse,
    AchievementListResponse,
    ErrorResponse,
)
from src.repository.achievements_repository import AchievementsRepository
from src.service.achievements_service import (
    AchievementsService,
    UnavailableProgressProvider,
)
from src.utils.achievements_errors import (
    AchievementDataUnavailableError,
    AchievementNotFoundError,
    AchievementRepositoryError,
    AuthenticationRequiredError,
    build_error_response,
    request_id_for,
)
from src.validators.achievements_validations import (
    AchievementCategoryFilter,
    AchievementListQuery,
    AchievementSort,
    AchievementStatusFilter,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/achievements", tags=["Achievements"])


def get_authenticated_founder_id(request: Request) -> UUID:
    """Read founder identity supplied by existing authentication middleware."""
    founder_uuid = getattr(request.state, "founder_id", None)
    if founder_uuid is None:
        raise AuthenticationRequiredError
    try:
        return UUID(str(founder_uuid))
    except (ValueError, TypeError, AttributeError) as error:
        raise AuthenticationRequiredError from error


def get_achievements_service(
    database: Annotated[Session, Depends(get_database)],
) -> AchievementsService:
    """Build the service with request-scoped database dependencies."""
    return AchievementsService(
        AchievementsRepository(database),
        UnavailableProgressProvider(),
    )


def _success_metadata(request: Request) -> dict[str, object]:
    """Return standard successful response metadata."""
    return {
        "request_id": request_id_for(request),
        "timestamp": datetime.now(timezone.utc),
    }


def _internal_error(request: Request, error: Exception) -> object:
    """Log an internal failure and return the documented safe error envelope."""
    logger.exception("Achievements request failed", exc_info=error)
    return build_error_response(
        request=request,
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        error="An unexpected error occurred while retrieving achievements",
        message="Internal Server Error",
        error_code="INTERNAL_SERVER_ERROR",
    )


@router.get(
    "",
    response_model=AchievementListResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Bad Request"},
        401: {"model": ErrorResponse, "description": "Unauthorized"},
        429: {"model": ErrorResponse, "description": "Too Many Requests"},
        500: {"model": ErrorResponse, "description": "Internal Server Error"},
    },
)
def list_achievements(
    request: Request,
    founder_uuid: Annotated[UUID, Depends(get_authenticated_founder_id)],
    service: Annotated[AchievementsService, Depends(get_achievements_service)],
    status_filter: Annotated[
        AchievementStatusFilter | None, Query(alias="status")
    ] = None,
    search: str | None = None,
    category: AchievementCategoryFilter | None = None,
    sort: AchievementSort | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int, Query(ge=1)] = 10,
) -> AchievementListResponse | object:
    """List founder achievements with filtering, pagination, and KPI summary."""
    query = AchievementListQuery(
        status=status_filter,
        search=search,
        category=category,
        sort=sort,
        page=page,
        limit=limit,
    )
    try:
        kpi, achievements, pagination = service.list_achievements(
            founder_uuid,
            query,
        )
        return AchievementListResponse(
            status=status.HTTP_200_OK,
            msg="success",
            data={
                "kpi": kpi,
                "achievements": achievements,
                "pagination": pagination,
            },
            **_success_metadata(request),
        )
    except (AchievementDataUnavailableError, AchievementRepositoryError) as error:
        return _internal_error(request, error)
    except Exception as error:
        return _internal_error(request, error)


@router.get(
    "/{achievement_uuid}",
    response_model=AchievementDetailResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Bad Request"},
        401: {"model": ErrorResponse, "description": "Unauthorized"},
        404: {"model": ErrorResponse, "description": "Not Found"},
        429: {"model": ErrorResponse, "description": "Too Many Requests"},
        500: {"model": ErrorResponse, "description": "Internal Server Error"},
    },
)
def get_achievement(
    request: Request,
    achievement_uuid: UUID,
    founder_uuid: Annotated[UUID, Depends(get_authenticated_founder_id)],
    service: Annotated[AchievementsService, Depends(get_achievements_service)],
) -> AchievementDetailResponse | object:
    """Return an achievement only when it is active and founder-visible."""
    try:
        achievement = service.get_achievement(founder_uuid, achievement_uuid)
        return AchievementDetailResponse(
            status=status.HTTP_200_OK,
            msg="success",
            data=achievement.model_dump(),
            **_success_metadata(request),
        )
    except AchievementNotFoundError:
        return build_error_response(
            request=request,
            status_code=status.HTTP_404_NOT_FOUND,
            error="Achievement not found",
            message="Not Found",
            error_code="NOT_FOUND",
        )
    except (AchievementDataUnavailableError, AchievementRepositoryError) as error:
        return _internal_error(request, error)
    except Exception as error:
        return _internal_error(request, error)
