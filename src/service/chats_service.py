import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from src.repository import chats_repository
from src.service import chat_user_service


async def get_chats(
    database: AsyncSession,
    search: str | None,
    page: int,
    limit: int,
    sort_by: str,
    sort_order: str,
    user_id: uuid.UUID,
) -> dict[str, Any]:
    """Calculate the offset and build paginated Chat list data."""
    offset = (page - 1) * limit
    user_id = await chat_user_service.validate_requested_user_id(
        database=database,
        user_id=user_id,
    )
    chats, total_count = await chats_repository.get_chats(
        database=database,
        search=search,
        offset=offset,
        limit=limit,
        sort_by=sort_by,
        sort_order=sort_order,
        user_id=user_id,
    )

    return {
        "chats": chats,
        "pagination": {
            "page": page,
            "limit": limit,
            "total_count": total_count,
            "total_pages": (total_count + limit - 1) // limit,
        },
    }
