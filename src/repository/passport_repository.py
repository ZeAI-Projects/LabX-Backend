"""Passport persistence, with owner-level serialization inherited from the shared repository."""

from uuid import UUID

from sqlalchemy import select

from src.models.passport_model import FounderPassport
from src.repository.founder_repository import FounderRepository


class PassportRepository(FounderRepository):
    async def get_passports(self, user_id: UUID) -> list[FounderPassport]:
        """Include historical records so upserts cannot silently create a duplicate cycle."""
        result = await self.session.scalars(
            select(FounderPassport)
            .where(FounderPassport.user_id == user_id)
            .order_by(FounderPassport.application_number.desc()),
        )
        return list(result)
