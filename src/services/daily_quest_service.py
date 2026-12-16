
import uuid
from typing import Any

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from src.exceptions import (
    DailyQuestRepositoryError,
    DailyQuestValidationError,
)
from src.repositories import daily_quest_repository


async def list_daily_quests(
    database: AsyncSession,
) -> list[dict[str, Any]]:
    """List quests while translating infrastructure failures."""
    try:
        return await daily_quest_repository.list_daily_quests(database)

    except OSError as exc:
        raise DailyQuestRepositoryError(
            "Daily Quest database endpoint is unreachable"
        ) from exc

    except SQLAlchemyError as exc:
        raise DailyQuestRepositoryError(
            "Daily Quest database operation failed"
        ) from exc


async def submit_daily_quest(
    database: AsyncSession,
    user_id: uuid.UUID,
    quest_uuid: uuid.UUID,
    quest_description: str,
) -> None:
    """Submit a quest answer and translate persistence and validation errors."""
    try:
        await daily_quest_repository.submit_daily_quest(
            database=database,
            user_id=user_id,
            quest_uuid=quest_uuid,
            quest_description=quest_description,
        )

    except ValueError as exc:
        await database.rollback()
        raise DailyQuestValidationError(str(exc)) from exc

    except OSError as exc:
        await database.rollback()
        raise DailyQuestRepositoryError(
            "Daily Quest database endpoint is unreachable"
        ) from exc

    except SQLAlchemyError as exc:
        await database.rollback()
        raise DailyQuestRepositoryError(
            "Daily Quest submission failed"
        ) from exc
