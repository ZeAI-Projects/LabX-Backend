import uuid
from typing import Any

from fastapi import HTTPException, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from src.services import dashboard_service
from src.utils.helper_utils import utc_timestamp
from src.models.dashboard_schemas import DashboardDashboardData


async def get_dashboard(
    database: AsyncSession,
    user_id: uuid.UUID,
    roadmap_uuid: str | None = None,
) -> JSONResponse:
    """Validate Dashboard inputs and construct the successful API response."""
    selected_roadmap = None
    if roadmap_uuid is not None:
        try:
            selected_roadmap = uuid.UUID(roadmap_uuid)
        except (ValueError, AttributeError, TypeError):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="roadmap_uuid must be a valid UUID",
            ) from None

    dashboard: dict[str, Any] | None = await dashboard_service.get_dashboard(
        database,
        user_id,
        selected_roadmap,
    )
    if dashboard is None:
        if selected_roadmap is not None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No dashboard data was found for the supplied roadmap_uuid",
            )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No dashboard data was found for the authenticated user",
        )

    validated_data = DashboardDashboardData.model_validate(dashboard)

    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={
            "status": status.HTTP_200_OK,
            "message": "Dashboard retrieved successfully",
            "data": jsonable_encoder(validated_data),
            "request_id": str(uuid.uuid4()),
            "timestamp": utc_timestamp(),
        },
    )
