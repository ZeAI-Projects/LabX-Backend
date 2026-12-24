
"""Founder Passport database queries."""

import logging
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.passport_model import FounderPassport


logger = logging.getLogger(__name__)


# =========================================================
# GET FOUNDER PASSPORT RECORDS
# =========================================================

async def get_passports(
    database: AsyncSession,
    user_id: UUID,
) -> list[FounderPassport]:
    """
    Fetch all Founder Passport records belonging to a founder.

    Includes:
        - Active applications
        - Draft applications
        - Pending applications
        - Approved applications
        - Rejected applications
        - Revoked applications
        - Historical inactive records

    Records are ordered by application number and creation
    timestamp in descending order.
    """

    try:
        statement = (
            select(FounderPassport)
            .where(
                FounderPassport.user_id == user_id,
            )
            .order_by(
                FounderPassport.application_number.desc(),
                FounderPassport.created_at.desc(),
                FounderPassport.id.desc(),
            )
        )

        result = await database.execute(
            statement,
        )

        passports = result.scalars().all()

        logger.debug(
            "Fetched %s Founder Passport records for user %s",
            len(passports),
            user_id,
        )

        return list(passports)

    except Exception:
        logger.exception(
            "Failed to fetch Founder Passport records for user %s",
            user_id,
        )
        raise
