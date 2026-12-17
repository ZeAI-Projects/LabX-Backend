import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.orm_models import User


async def get_active_user_id(
    database: AsyncSession,
    user_id: uuid.UUID,
) -> uuid.UUID | None:
    """Return the requested active Chat user ID, if it exists."""
    result = await database.execute(
        select(User.id)
        .where(
            User.id == user_id,
            User.is_active.is_(True),
        )
        .with_for_update(read=True)
    )
    return result.scalar_one_or_none()
