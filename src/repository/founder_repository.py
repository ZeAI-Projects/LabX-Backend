import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def get_active_founder_id(
    database: AsyncSession,
    founder_id: uuid.UUID,
) -> uuid.UUID | None:
    """Return the requested active Founder ID, if it exists."""
    result = await database.execute(
        text(
            """
            SELECT id
            FROM public.users
            WHERE id = :founder_id
              AND role = 'FOUNDER'
              AND is_active IS TRUE
            FOR SHARE
            """
        ),
        {"founder_id": founder_id},
    )
    return result.scalar_one_or_none()
