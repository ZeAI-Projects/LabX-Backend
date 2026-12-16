from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from src.services import achievements_service
from src.utils.helper_utils import send_response


async def get_achievements(database: AsyncSession) -> JSONResponse:
    """Return the existing Achievements response envelope."""
    achievements = await achievements_service.get_achievements(database)
    return send_response(
        status_message="Achievements fetched successfully",
        data=jsonable_encoder(achievements),
    )
