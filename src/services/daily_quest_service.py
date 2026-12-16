
import logging
import uuid
from typing import Any

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from src.exceptions import (
    DailyQuestRepositoryError,
    DailyQuestValidationError,
)
from src.repositories import daily_quest_repository


logger = logging.getLogger(__name__)


async def list_daily_quests(
    database: AsyncSession,
) -> list[dict[str, Any]]:
    """Retrieve active Daily Quests from the repository."""
    try:
        quests = await daily_quest_repository.list_daily_quests(
            database,
        )

        return quests

    except OSError as exc:
        logger.exception("Daily Quest database connectivity error")
        raise DailyQuestRepositoryError(
            "Daily Quest database endpoint is unreachable"
        ) from exc

    except SQLAlchemyError as exc:
        logger.exception("Unexpected error while retrieving Daily Quests")
        raise DailyQuestRepositoryError(
            "Daily Quest database operation failed"
        ) from exc


async def submit_daily_quest(
    database: AsyncSession,
    user_id: uuid.UUID,
    quest_uuid: uuid.UUID,
    quest_description: str,
) -> None:
    """Submit a founder's Daily Quest response."""
    try:
        await daily_quest_repository.submit_daily_quest(
            database=database,
            user_id=user_id,
            quest_uuid=quest_uuid,
            quest_description=quest_description,
        )

    except ValueError as exc:
        await database.rollback()
        logger.warning("Daily Quest validation failed: %s", exc)
        raise DailyQuestValidationError(str(exc)) from exc

    except OSError as exc:
        await database.rollback()
        logger.exception("Daily Quest database connectivity error")
        raise DailyQuestRepositoryError(
            "Daily Quest database endpoint is unreachable"
        ) from exc

    except SQLAlchemyError as exc:
        await database.rollback()
        logger.exception("Unexpected error while submitting Daily Quest")
        raise DailyQuestRepositoryError(
            "Daily Quest submission failed"
        ) from exc
