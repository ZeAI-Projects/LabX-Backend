
"""Leaderboard controller."""

import logging
import uuid

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.leaderboard_schemas import LeaderboardQuery
from src.service import leaderboard_service
from src.utils.api_errors import envelope

logger = logging.getLogger(__name__)


async def get_leaderboard(
    request: Request,
    database: AsyncSession,
    query: LeaderboardQuery,
    user_id: uuid.UUID,
):
    """Retrieve the leaderboard for the authenticated founder."""

    try:
        result = await leaderboard_service.get_leaderboard(
            database=database,
            user_id=user_id,
            query=query,
        )

        logger.info(
            "Leaderboard retrieved successfully for user_id=%s",
            user_id,
        )

        return envelope(
            request=request,
            status=200,
            message="Leaderboard retrieved successfully.",
            data=result.model_dump(mode="json"),
        )

    except Exception:
        logger.exception(
            "Failed to retrieve leaderboard for user_id=%s",
            user_id,
        )
        raise
