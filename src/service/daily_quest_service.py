
"""Daily Quest reads and founder response submissions."""

import logging
from typing import Any
from uuid import UUID

from sqlalchemy.exc import (
    InterfaceError,
    OperationalError,
    SQLAlchemyError,
)
from sqlalchemy.ext.asyncio import AsyncSession

from src.exceptions import (
    DailyQuestRepositoryError,
    DailyQuestValidationError,
)
from src.repository import daily_quest_repository


logger = logging.getLogger(__name__)


async def list_daily_quests(
    database: AsyncSession,
) -> list[dict[str, Any]]:
    """
    Retrieve active Daily Quests.

    The quest catalogue is shared across authenticated founders.
    """

    try:
        quests = await daily_quest_repository.list_daily_quests(
            database=database,
        )

        return quests

    except (OperationalError, InterfaceError, OSError) as exc:
        logger.exception(
            "Daily Quest database connectivity error"
        )

        raise DailyQuestRepositoryError(
            "Daily Quest database endpoint is unreachable"
        ) from exc

    except SQLAlchemyError as exc:
        logger.exception(
            "Daily Quest database operation failed while retrieving quests"
        )

        raise DailyQuestRepositoryError(
            "Daily Quest database operation failed"
        ) from exc

    except Exception:
        logger.exception(
            "Unexpected error while retrieving Daily Quests"
        )
        raise


async def submit_daily_quest(
    database: AsyncSession,
    user_id: UUID,
    quest_uuid: UUID,
    quest_description: str,
) -> None:
    """
    Submit an authenticated founder's Daily Quest response.

    The authenticated user UUID is passed from the controller.
    """

    try:
        await daily_quest_repository.submit_daily_quest(
            database=database,
            user_id=user_id,
            quest_uuid=quest_uuid,
            quest_description=quest_description,
        )

    except ValueError as exc:
        await database.rollback()

        logger.warning(
            "Daily Quest validation failed for user %s: %s",
            user_id,
            str(exc),
        )

        raise DailyQuestValidationError(
            str(exc)
        ) from exc

    except (OperationalError, InterfaceError, OSError) as exc:
        await database.rollback()

        logger.exception(
            "Daily Quest database connectivity error for user %s",
            user_id,
        )

        raise DailyQuestRepositoryError(
            "Daily Quest database endpoint is unreachable"
        ) from exc

    except SQLAlchemyError as exc:
        await database.rollback()

        logger.exception(
            "Daily Quest submission database error for user %s",
            user_id,
        )

        raise DailyQuestRepositoryError(
            "Daily Quest submission failed"
        ) from exc

    except Exception:
        await database.rollback()

        logger.exception(
            "Unexpected error while submitting Daily Quest for user %s",
            user_id,
        )
        raise