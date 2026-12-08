from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from src.repository import chats_repository


async def get_chats(
    database: AsyncSession,
    search: str | None,
    page: int,
    limit: int,
    sort_by: str,
    sort_order: str,
) -> dict[str, Any]:
    """Build the paginated Chat list response data."""
    offset = (page - 1) * limit
    chats, total_count = await chats_repository.get_chats(
        database=database,
        search=search,
        offset=offset,
        limit=limit,
        sort_by=sort_by,
        sort_order=sort_order,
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
