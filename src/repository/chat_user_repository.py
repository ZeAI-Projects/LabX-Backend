import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def get_active_user_id(
    database: AsyncSession,
    user_id: uuid.UUID,
) -> uuid.UUID | None:
    """Return the requested active Chat user ID, if it exists."""
    result = await database.execute(
        text(
            """
            SELECT id
            FROM public.users
            WHERE id = :user_id
              AND is_active IS TRUE
            FOR SHARE
            """
        ),
        {"user_id": user_id},
    )
    return result.scalar_one_or_none()
