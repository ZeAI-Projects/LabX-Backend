import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.orm_models import Roadmap


async def has_owned_active_roadmap(
    database: AsyncSession,
    *,
    roadmap_uuid: uuid.UUID,
    user_id: uuid.UUID,
) -> bool:
    """Return whether an active Roadmap belongs to the supplied user."""
    result = await database.execute(
        select(Roadmap.id)
        .where(
            Roadmap.id == roadmap_uuid,
            Roadmap.user_id == user_id,
            Roadmap.is_active.is_(True),
        )
        .with_for_update(read=True)
    )
    return result.scalar_one_or_none() is not None
