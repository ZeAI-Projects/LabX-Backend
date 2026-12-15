import logging

from fastapi import status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from src.service import achievements_service
from src.utils.helper_utils import send_response


async def get_achievements(database: AsyncSession) -> JSONResponse:
    try:
        achievements = await achievements_service.get_achievements(database)
        return send_response(
            status_code=status.HTTP_200_OK,
            status_message="Achievements fetched successfully",
            data=jsonable_encoder(achievements),
        )
    except SQLAlchemyError as exc:
        logging.getLogger(__name__).error("Achievement query failed (%s)", type(exc).__name__)
        return send_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            status_message="Failed to fetch achievements",
            data=None,
        )
