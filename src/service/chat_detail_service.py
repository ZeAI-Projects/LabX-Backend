import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from src.repository import chat_detail_repository


async def get_chat_by_id(
    database: AsyncSession,
    chat_id: uuid.UUID,
) -> dict[str, Any] | None:
    return await chat_detail_repository.get_chat_by_id(
        database=database,
        chat_id=chat_id,
    )
