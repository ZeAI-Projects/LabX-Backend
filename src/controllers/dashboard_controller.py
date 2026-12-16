
import uuid
from typing import Any

from fastapi import HTTPException, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from src.services import dashboard_service
from src.utils.helper_utils import utc_timestamp
from src.models.dashboard_schemas import DashboardDashboardData


# Development mock user ID
MOCK_USER_ID = uuid.UUID("31b3e1f7-b781-49d9-9139-8bc18d336eaa")


async def get_dashboard(
    database: AsyncSession,
    roadmap_uuid: str | None = None,
) -> JSONResponse:
    """Validate Dashboard inputs and construct the successful API response."""

    selected_roadmap = None

    # Validate roadmap UUID
    if roadmap_uuid is not None:
        try:
            selected_roadmap = uuid.UUID(roadmap_uuid)
        except (ValueError, AttributeError, TypeError):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="roadmap_uuid must be a valid UUID",
            ) from None

    # Retrieve Dashboard data using the mock user ID
    dashboard: dict[str, Any] | None = await dashboard_service.get_dashboard(
        database,
        MOCK_USER_ID,
        selected_roadmap,
    )

    # Handle missing Dashboard data
    if dashboard is None:
        if selected_roadmap is not None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No dashboard data was found for the supplied roadmap_uuid",
            )

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No dashboard data was found for the configured mock user",
        )

    # Validate response data
    validated_data = DashboardDashboardData.model_validate(dashboard)

    # Build successful response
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
