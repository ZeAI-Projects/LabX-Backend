
import logging
import uuid

from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.daily_quest_model import Quest, UserQuest


logger = logging.getLogger(__name__)


async def list_daily_quests(
    database: AsyncSession,
) -> list[dict[str, Any]]:
    """Retrieve all active Daily Quest definitions."""
    try:
        result = await database.execute(
            select(Quest)
            .where(Quest.is_active.is_(True))
            .order_by(Quest.created_at, Quest.id)
        )

        quests = result.scalars().all()

        return [
            {
                "quest_uuid": quest.id,
                "quest_name": quest.name,
                "duration": quest.duration,
                "reward": quest.reward,
            }
            for quest in quests
        ]

    except Exception:
        logger.exception(
            "Unexpected error while retrieving Daily Quests"
        )
        raise


async def submit_daily_quest(
    database: AsyncSession,
    user_id: uuid.UUID,
    quest_uuid: uuid.UUID,
    quest_description: str,
) -> None:
    """Validate and persist a founder's Daily Quest response."""
    try:
        result = await database.execute(
            select(Quest).where(
                Quest.id == quest_uuid,
                Quest.is_active.is_(True),
            )
        )

        quest = result.scalar_one_or_none()

        if quest is None:
            raise ValueError(
                "The requested quest does not exist or is inactive."
            )

        user_quest = UserQuest(
            id=uuid.uuid4(),
            quest_uuid=quest_uuid,
            user_uuid=user_id,
            user_quest_description=quest_description,
            labx_coins=quest.reward,
            is_active=True,
            created_at=datetime.utcnow(),
            created_by=user_id,
        )

        database.add(user_quest)
        await database.commit()

    except ValueError:
        logger.warning(
            "Daily Quest submission rejected: quest not found or inactive"
        )
        raise

    except Exception:
        await database.rollback()
        logger.exception(
            "Unexpected error while submitting Daily Quest"
        )
        raise
