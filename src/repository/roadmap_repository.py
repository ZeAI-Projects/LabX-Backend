import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def has_owned_active_roadmap(
    database: AsyncSession,
    *,
    roadmap_uuid: uuid.UUID,
    user_id: uuid.UUID,
) -> bool:
    """Return whether an active Roadmap belongs to the supplied user."""
    result = await database.execute(
        text(
            """
            SELECT id
            FROM public.roadmaps
            WHERE id = :roadmap_uuid
              AND user_id = :user_id
              AND is_active IS TRUE
            FOR SHARE
            """
        ),
        {
            "roadmap_uuid": roadmap_uuid,
            "user_id": user_id,
        },
    )
    return result.scalar_one_or_none() is not None
