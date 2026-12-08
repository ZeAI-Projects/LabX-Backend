from fastapi import status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from src.service import suggestions_service
from src.utils.helper_utils import send_api_response


async def get_suggestions(database: AsyncSession) -> JSONResponse:
    """Return four active global chat suggestions."""
    try:
        suggestions = await suggestions_service.get_suggestions(database)
        return send_api_response(
            status_code=status.HTTP_200_OK,
            message="Suggestions retrieved successfully",
            data={"suggestions": jsonable_encoder(suggestions)},
        )
    except Exception as exc:
        print(f"Suggestions controller error: {type(exc).__name__}")
        return send_api_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            message="Internal server error",
            error="An unexpected error occurred while retrieving suggestions.",
        )
