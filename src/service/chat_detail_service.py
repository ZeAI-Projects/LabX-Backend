import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from src.repository import chat_detail_repository
from src.service import founder_service


async def get_chat_by_id(
    database: AsyncSession,
    chat_id: uuid.UUID,
    founder_id: uuid.UUID,
) -> dict[str, Any] | None:
    """Return a Chat detail record from the repository."""
    founder_id = await founder_service.validate_requested_founder_id(
        database=database,
        founder_id=founder_id,
    )
    return await chat_detail_repository.get_chat_by_id(
        database=database,
        chat_id=chat_id,
        founder_id=founder_id,
    )
