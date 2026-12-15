"""Passport queries; shared founder functions provide owner locking and persistence."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.passport_model import FounderPassport


async def get_passports(database: AsyncSession, user_id: UUID) -> list[FounderPassport]:
    """Include historical records so upserts cannot silently create a duplicate cycle."""
    result = await database.scalars(
        select(FounderPassport)
        .where(FounderPassport.user_id == user_id)
        .order_by(FounderPassport.application_number.desc()),
    )
    return list(result)
