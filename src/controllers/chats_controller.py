from fastapi import status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from src.service import chats_service
from src.utils.helper_utils import send_api_response


async def get_chats(
    database: AsyncSession,
    search: str | None,
    page: int,
    limit: int,
    sort_by: str,
    sort_order: str,
) -> JSONResponse:
    """Return paginated summaries for active Founder Chats."""
    try:
        chats = await chats_service.get_chats(
            database=database,
            search=search,
            page=page,
            limit=limit,
            sort_by=sort_by,
            sort_order=sort_order,
        )
        return send_api_response(
            status_code=status.HTTP_200_OK,
            message="Chats retrieved successfully",
            data=jsonable_encoder(chats),
        )
    except Exception as exc:
        print(f"Chats controller error: {type(exc).__name__}")
        return send_api_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            message="Internal server error",
            error="An unexpected error occurred.",
        )
