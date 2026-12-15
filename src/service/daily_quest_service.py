from typing import Any

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from src.exceptions import DashboardConnectivityError, DashboardRepositoryError
from src.repository import daily_quest_repository


async def list_daily_quests(database: AsyncSession) -> list[dict[str, Any]]:
    try:
        return await daily_quest_repository.list_daily_quests(database)
    except OSError as exc:
        raise DashboardConnectivityError("Database endpoint is unreachable") from exc
    except SQLAlchemyError as exc:
        raise DashboardRepositoryError("Daily quest database operation failed") from exc
