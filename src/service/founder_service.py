import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from src.exceptions import InvalidFounderSelectionError
from src.repository import founder_repository


async def validate_requested_founder_id(
    database: AsyncSession,
    founder_id: uuid.UUID,
) -> uuid.UUID:
    """Validate a requested ID as an active Founder."""
    active_founder_id = await founder_repository.get_active_founder_id(
        database=database,
        founder_id=founder_id,
    )
    if active_founder_id is None:
        raise InvalidFounderSelectionError()
    return active_founder_id
